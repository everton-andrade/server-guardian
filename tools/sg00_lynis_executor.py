"""Root-only fixed Lynis installer, activated by a systemd path unit.

No shell, no peer socket, no package or command parameters. The service
processes root-owned jobs signed by the M00 broker, not caller supplied tasks.
"""
from __future__ import annotations

import base64
import json
import os
from pathlib import Path
import stat
import sys
from typing import Any, Callable

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from p2_execution_receipts import _read_safe_file
from p2_privileged_broker import STATE
from p2_signed_policy import canonical
from sg00_lynis_apt_install import InstallRejected, install_lynis
from sg00_lynis_backend import audit
from sg00_lynis_broker_receipts import verify
from sg00_lynis_queue import INTENT, ALLOWED, QUEUE, guarded_dir, identifier, write_new


class ExecutorDenied(ValueError):
    """Signed authorization or local filesystem invariant rejected."""


def trusted_broker_key(root: Path = STATE) -> dict[str, str]:
    """Derive pinned public identity from root-owned private receipt key."""
    key = _read_safe_file(root / 'p2-receipt-signing.key', owner=0)
    if len(key) != 32:
        raise ExecutorDenied('Invalid broker receipt key')
    public = Ed25519PrivateKey.from_private_bytes(key).public_key().public_bytes(
        Encoding.Raw, PublicFormat.Raw)
    return {'schema': 'sg00.p2-receipt-public.v1',
            'public_key': base64.b64encode(public).decode('ascii')}


def decode_job(data: bytes, trusted: dict[str, str]) -> dict[str, Any]:
    """Reject all unknown or unsigned job properties."""
    if len(data) > 16_384:
        raise ExecutorDenied('Oversize job')

    def unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        obj: dict[str, Any] = {}
        for key, value in pairs:
            if key in obj:
                raise ExecutorDenied('Duplicate JSON key')
            obj[key] = value
        return obj

    job = json.loads(data, object_pairs_hook=unique)
    if not isinstance(job, dict) or set(job) != {'request', 'intent', 'receipt'}:
        raise ExecutorDenied('Invalid job schema')
    request, intent = job['request'], job['intent']
    if not isinstance(request, dict) or not isinstance(intent, dict):
        raise ExecutorDenied('Invalid job body')
    if (set(intent) != {'schema', 'request_id', 'execution_id', 'operation', 'approved_install'}
            or intent['schema'] != INTENT
            or intent['operation'] not in ALLOWED
            or intent['approved_install'] is not (intent['operation'] == 'package.install.lynis')
            or request.get('operation') != intent['operation']
            or request.get('approved_install') is not intent['approved_install']
            or request.get('request_id') != intent['request_id']
            or request.get('execution_id') != intent['execution_id']):
        raise ExecutorDenied('Invalid install intent')
    identifier(intent['request_id'])
    identifier(intent['execution_id'])
    if not verify(job['receipt'], request, intent, trusted):
        raise ExecutorDenied('Invalid broker endorsement')
    return request


def _failure_result(exc: Exception) -> dict[str, str]:
    """Expose only bounded allowlisted APT validation failures."""
    result = {'schema': 'sg00.lynis-executor-error.v1',
              'status': 'failed', 'changed': 'unknown',
              'error': type(exc).__name__}
    if isinstance(exc, InstallRejected):
        # An operational validation message, not shell output or private data.
        result['detail'] = ''.join(
            char if char == '\n' or ' ' <= char <= '~' else '?'
            for char in str(exc)
        )[:240]
    return result


def consume_one(path: Path, *, queue: Path, trusted: dict[str, str],
                install: Callable[[], dict[str, Any]],
                audit_run: Callable[[str], dict[str, Any]] = audit) -> None:
    """Rename first: interrupted jobs never execute a second time."""
    ident = identifier(path.stem)
    claimed = queue / 'processing' / path.name
    os.rename(path, claimed)
    try:
        info = claimed.lstat()
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != 0
                or info.st_mode & 0o077 or info.st_size > 16_384):
            raise ExecutorDenied('Unsafe job file')
        request = decode_job(claimed.read_bytes(), trusted)
        if request['request_id'] != ident:
            raise ExecutorDenied('Job identifier mismatch')
        # No retry after partial execution; failures require reconciliation.
        result = (install() if request['operation'] == 'package.install.lynis'
                  else audit_run(request['execution_id']))
        if not isinstance(result, dict):
            raise ExecutorDenied('Invalid installation outcome')
    except Exception as exc:  # Failed jobs remain failed; no automatic retry.
        result = _failure_result(exc)
    write_new(queue / 'results' / (ident + '.json'),
              canonical({'request_id': ident, 'result': result}))
    claimed.unlink()


def main() -> int:
    if os.geteuid() != 0:
        print('SG00_LYNIS_EXECUTOR=FAIL root_required', file=sys.stderr)
        return 2
    for name in ('jobs', 'processing', 'results'):
        guarded_dir(QUEUE / name)
    trusted = trusted_broker_key()
    # Process a bounded batch. systemd.path reactivates if jobs remain.
    for path in sorted((QUEUE / 'jobs').glob('*.json'))[:32]:
        consume_one(path, queue=QUEUE, trusted=trusted, install=install_lynis)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
