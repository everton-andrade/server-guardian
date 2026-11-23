"""Host-only SG00 P3D acceptance: signed inspect, replay, P1 regression.

No package installation, configuration hardening, or Lynis audit performed.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import secrets
import subprocess
import sys
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'sg-module00-controller-agent-v0.1'))
sys.path.insert(0, str(ROOT / 'tools'))

from p1_lab import AGENT_DOC, signed_exchange
from p2_agent_acceptance import ok, run, ssh
from p2_signed_policy import canonical
from sg00.identity import read_public, sign, verify
from sg00_lynis_signed_policy import DOMAIN, PURPOSE

CONTROLLER_STATE = Path.home() / '.local/state/sg00-controller-lab-v03'


def authorized_inspect(server_id: str) -> bytes:
    controller = read_public(CONTROLLER_STATE / 'identity.json', 'controller')
    now = datetime.now(timezone.utc)
    unsigned = {
        'schema': 1, 'purpose': PURPOSE,
        'request_id': str(uuid4()), 'controller_id': controller['id'],
        'server_id': server_id, 'execution_id': str(uuid4()),
        'operation': 'audit.lynis.inspect', 'approved_install': False,
        'issued_at': now.isoformat(timespec='microseconds').replace('+00:00', 'Z'),
        'expires_at': (now + timedelta(seconds=90)).isoformat(
            timespec='microseconds').replace('+00:00', 'Z'),
        'nonce': secrets.token_hex(24),
    }
    return canonical({**unsigned, 'signature': sign(DOMAIN + canonical(unsigned), CONTROLLER_STATE)}) + b'\n'


def validate_response(body: bytes, agent: dict[str, str]) -> dict[str, object]:
    raw = json.loads(ok(ssh(body), 'Signed Lynis SSH inspect'))
    if not isinstance(raw, dict):
        raise RuntimeError('Invalid Agent response')
    signed_document = dict(raw)
    signature = signed_document.pop('signature')
    request = json.loads(body)
    broker = signed_document.get('broker_result')
    if (signed_document.get('schema') != 'sg00.lynis-agent-result.v1'
            or signed_document.get('request_id') != request['request_id']
            or signed_document.get('execution_id') != request['execution_id']
            or signed_document.get('server_id') != agent['id']
            or signed_document.get('broker_server_id') != request['server_id']
            or signed_document.get('operation') != request['operation']
            or not isinstance(broker, dict)
            or broker.get('schema') != 'sg00.lynis-broker-result.v1'
            or broker.get('request_id') != request['request_id']
            or broker.get('execution_id') != request['execution_id']
            or broker.get('server_id') != request['server_id']
            or broker.get('controller_id') != request['controller_id']
            or not verify(canonical(signed_document), signature, agent)):
        raise RuntimeError('Unverifiable or mismatched Agent receipt')
    return broker


def main() -> int:
    try:
        ok(run(['vagrant', 'rsync'], timeout=180), 'Sync vagrant')
        print(ok(run(['vagrant', 'ssh', '-c',
                      'sudo bash /vagrant/provisioning/14-lynis-p3d-route.sh'],
                     timeout=120), 'Install route').decode())
        policy_bytes = ok(run(['vagrant', 'ssh', '-c',
                               'sudo cat /var/lib/server-guardian/p2-broker-lab/p2-policy.json']),
                          'Public policy')
        policy = json.loads(policy_bytes)
        agent = read_public(AGENT_DOC, 'agent')
        body = authorized_inspect(policy['server_id'])
        receipt = validate_response(body, agent)
        result = receipt['result']
        if not isinstance(result, dict) or result.get('schema') != 'sg00.lynis-inspection.v1':
            raise RuntimeError('Unexpected inspection result')
        if receipt.get('broker_receipt_verified') is not False:
            raise RuntimeError('Broker attestation incorrectly claimed')
        print('PASS: signed Lynis inspect via restricted SSH/socket')
        if ssh(body).returncode == 0:
            raise RuntimeError('Replay accepted')
        print('PASS: signed authorization replay rejected')
        if signed_exchange()['status'] != 'success':
            raise RuntimeError('P1 audit regression')
        print('PASS: signed P1 audit preserved')
        print('SG00_LYNIS_P3D_REMOTE=PASS inspect=yes install=no audit_artifacts=no')
        return 0
    except (RuntimeError, ValueError, KeyError, TypeError, OSError,
            subprocess.TimeoutExpired) as exc:
        print(f'SG00_LYNIS_P3D_REMOTE=FAIL reason={exc}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
