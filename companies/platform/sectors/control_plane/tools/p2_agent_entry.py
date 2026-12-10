"""P1 SSH forced-command entrypoint with optional P2 fixture forwarding.

No shell, no system paths, no sudo, no caller-selected executable. The root
broker validates signatures/permissions again; the Agent signs its receipt.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import stat
import sys
from typing import Any

from sg00.identity import read_public, sign
from sg00.sg02_bridge import FIELDS as SG02_FIELDS, issue as issue_sg02
from sg00.security import process
from p2_socket_client import exchange
from sg00_lynis_envelope import FIELDS as LYNIS_FIELDS, ARTIFACT_FIELDS, PURPOSE as LYNIS_PURPOSE, OPERATIONS as LYNIS_OPERATIONS

from sg00_sysctl_envelope import FIELDS as SYSCTL_FIELDS, PURPOSE as SYSCTL_PURPOSE, OPERATION as SYSCTL_OPERATION

MAX_INPUT = 65536
P2_KEYS = frozenset({
    'schema', 'request_id', 'controller_id', 'server_id', 'action',
    'payload', 'txid', 'issued_at', 'expires_at', 'nonce', 'signature',
})
ACTIONS = frozenset({'prepare', 'apply', 'recover', 'status', 'unresolved'})


class Rejected(ValueError):
    """Fail-closed request validation."""


def canonical(document: dict[str, Any]) -> bytes:
    return json.dumps(document, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=False, allow_nan=False).encode('utf-8')


def strict_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    obj: dict[str, Any] = {}
    for key, value in pairs:
        if key in obj:
            raise Rejected('Duplicate JSON field')
        obj[key] = value
    return obj


def classify(body: bytes) -> tuple[str, dict[str, Any]]:
    if not body or len(body) > MAX_INPUT:
        raise Rejected('Invalid request size')
    try:
        document = json.loads(body, object_pairs_hook=strict_object,
                              parse_constant=lambda _: (_ for _ in ()).throw(Rejected('Invalid number')))
    except (UnicodeError, ValueError) as exc:
        raise Rejected('Invalid request JSON') from exc
    if not isinstance(document, dict):
        raise Rejected('Expected JSON object')
    if 'protocol_version' in document and 'schema' not in document:
        return 'audit', document
    if set(document) == SG02_FIELDS and type(document['schema']) is int and document['schema'] == 1:
        if document['type'] != 'sg02.evidence-manifest.v1':
            raise Rejected('Unsupported SG02 evidence type')
        return 'sg02', document
    if set(document) == SYSCTL_FIELDS and type(document.get('schema')) is int:
        if (document['schema'] != 1 or document['purpose'] != SYSCTL_PURPOSE
                or document['operation'] != SYSCTL_OPERATION):
            raise Rejected('Unsupported sysctl operation')
        return 'sysctl', document
    lynis_artifact = document.get('operation') in {'audit.lynis.artifact.manifest', 'audit.lynis.artifact.chunk'}
    lynis_fields = LYNIS_FIELDS | ARTIFACT_FIELDS if lynis_artifact else LYNIS_FIELDS
    if set(document) == lynis_fields and type(document.get('schema')) is int and document['schema'] == 1:
        if (document['purpose'] != LYNIS_PURPOSE
                or document.get('operation') not in LYNIS_OPERATIONS):
            raise Rejected('Unknown Lynis operation')
        return 'lynis', document
    if set(document) == P2_KEYS and type(document['schema']) is int and document['schema'] == 1:
        if document['action'] not in ACTIONS:
            raise Rejected('Unsupported P2 action')
        return 'p2', document
    raise Rejected('Unknown request format')


def check_entrypoint(path: Path) -> None:
    info = path.lstat()
    if (not stat.S_ISREG(info.st_mode) or info.st_uid != 0
            or stat.S_IMODE(info.st_mode) & 0o022):
        raise Rejected('Unsafe bridge installation')


def _receipt(state: Path, request: dict[str, Any], result: dict[str, Any]) -> bytes:
    broker_result = result.get('result')
    if (result.get('request_id') != request['request_id']
            or not isinstance(broker_result, dict)
            or broker_result.get('action') != request['action']):
        raise Rejected('Untrusted broker response')
    agent = read_public(state / 'identity.json', 'agent')
    now = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
    unsigned = {
        'schema': 'p2-agent-receipt-v1', 'request_id': request['request_id'],
        'server_id': agent['id'], 'broker_server_id': request['server_id'],
        'action': request['action'],
        'completed_at': now, 'result': broker_result,
    }
    if 'broker_receipt' in result:
        if request['action'] != 'apply' or not isinstance(result['broker_receipt'], dict):
            raise Rejected('Unexpected broker receipt')
        # Agent signs the broker receipt as part of the SSH response.
        # Controller MUST independently validate the root broker signature.
        unsigned['broker_receipt'] = result['broker_receipt']
    unsigned['signature'] = sign(canonical(unsigned), state)
    return canonical(unsigned)


def _lynis_receipt(state: Path, request: dict[str, Any], result: dict[str, Any]) -> bytes:
    if (result.get('schema') != 'sg00.lynis-broker-result.v1'
            or result.get('request_id') != request['request_id']
            or result.get('controller_id') != request['controller_id']
            or result.get('server_id') != request['server_id']
            or result.get('execution_id') != request['execution_id']
            or result.get('operation') != request['operation']
            or not isinstance(result.get('result'), dict)):
        raise Rejected('Untrusted Lynis broker response')
    agent = read_public(state / 'identity.json', 'agent')
    unsigned = {
        'schema': 'sg00.lynis-agent-result.v1',
        'request_id': request['request_id'],
        'server_id': agent['id'],
        'broker_server_id': request['server_id'],
        'execution_id': request['execution_id'],
        'operation': request['operation'],
        'broker_result': result,
    }
    unsigned['signature'] = sign(canonical(unsigned), state)
    return canonical(unsigned)


def _sysctl_receipt(state: Path, request: dict[str, Any],
                    result: dict[str, Any]) -> bytes:
    if (result.get('schema') != 'sg00.sysctl-broker-result.v1'
            or result.get('execution_id') != request['execution_id']
            or result.get('request_id') != request['request_id']
            or result.get('controller_id') != request['controller_id']
            or result.get('server_id') != request['server_id']
            or result.get('operation') != request['operation']
            or result.get('parameter') != request['parameter']
            or not isinstance(result.get('result'), dict)
            or not isinstance(result.get('broker_receipt'), dict)):
        raise Rejected('Untrusted sysctl broker response')
    agent = read_public(state / 'identity.json', 'agent')
    unsigned = {
        'schema': 'sg00.sysctl-agent-result.v1',
        'request_id': request['request_id'],
        'execution_id': request['execution_id'],
        'server_id': agent['id'],
        'broker_server_id': request['server_id'],
        'operation': request['operation'],
        'parameter': request['parameter'],
        'broker_result': result,
    }
    unsigned['signature'] = sign(canonical(unsigned), state)
    return canonical(unsigned)


def dispatch(state: Path, body: bytes) -> bytes:
    kind, document = classify(body)
    if kind == 'audit':
        return process(state, body)
    if kind == 'sg02':
        return canonical(issue_sg02(state, document))
    if kind == 'sysctl':
        result = exchange(canonical(document))
        if result.get('status') == 'rejected':
            raise Rejected('Broker rejected sysctl operation')
        return _sysctl_receipt(state, document, result)
    if kind == 'lynis':
        result = exchange(canonical(document))
        if result.get('status') == 'rejected':
            raise Rejected('Broker rejected Lynis operation')
        return _lynis_receipt(state, document, result)
    # Never use a caller-supplied local executable or Unix socket path.
    result = exchange(canonical(document))
    if result.get('status') == 'rejected':
        raise Rejected('Broker rejected signed operation')
    return _receipt(state, document, result)


def main() -> int:
    parser = argparse.ArgumentParser(description='Server Guardian restricted SSH entry')
    parser.add_argument('--state', type=Path, required=True)
    args = parser.parse_args()
    os.umask(0o077)
    try:
        if os.environ.get('SSH_ORIGINAL_COMMAND'):
            raise Rejected('Remote commands are disabled')
        check_entrypoint(Path(__file__))
        body = sys.stdin.buffer.read(MAX_INPUT + 1)
        response = dispatch(args.state, body)
        if len(response) > MAX_INPUT:
            raise Rejected('Oversized response')
        sys.stdout.buffer.write(response + b'\n')
        sys.stdout.buffer.flush()
        return 0
    except (Rejected, ValueError, OSError, KeyError, TypeError) as exc:
        print(f'Rejected or unavailable: {type(exc).__name__}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
