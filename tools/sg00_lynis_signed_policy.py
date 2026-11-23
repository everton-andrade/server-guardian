"""M00 root-broker-only signed Lynis authorization. No execution endpoint.

Uses the existing root-owned P2 policy and shared persistent replay ledger.
This does not grant access to package manager, shell, Agent, or filesystem.
"""
from __future__ import annotations

import base64
import binascii
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from typing import Any
from uuid import UUID

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from p2_signed_policy import Denied, _claim, _policy, canonical

DOMAIN = b'server-guardian/lynis/authorization/v1\0'
OPERATIONS = frozenset({
    'audit.lynis.inspect', 'package.install.lynis', 'audit.lynis.run',
    'audit.lynis.artifact.manifest', 'audit.lynis.artifact.chunk',
})
FIELDS = frozenset({
    'schema', 'purpose', 'request_id', 'controller_id', 'server_id',
    'operation', 'execution_id', 'approved_install', 'issued_at',
    'expires_at', 'nonce', 'signature',
})
ARTIFACT_FIELDS = frozenset({'artifact_name', 'chunk_index', 'expected_sha256', 'expected_size'})
MAX_REQUEST = 4096
PURPOSE = 'sg00.lynis-authorization.v1'


def _uuid(value: Any) -> None:
    if type(value) is not str:
        raise Denied('Invalid identifier')
    try:
        if str(UUID(value)) != value:
            raise Denied('Noncanonical identifier')
    except ValueError as exc:
        raise Denied('Invalid identifier') from exc


def _time(value: Any) -> datetime:
    if type(value) is not str or not value.endswith('Z'):
        raise Denied('Invalid timestamp')
    try:
        parsed = datetime.fromisoformat(value[:-1] + '+00:00')
    except ValueError as exc:
        raise Denied('Invalid timestamp') from exc
    if parsed.utcoffset() != timedelta(0):
        raise Denied('Non-UTC timestamp')
    return parsed


def _unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise Denied('Duplicate JSON key')
        result[key] = value
    return result


def _parse(body: bytes, policy: dict[str, str], now: datetime) -> dict[str, Any]:
    if type(body) is not bytes or not 0 < len(body) <= MAX_REQUEST:
        raise Denied('Invalid request size')
    try:
        req = json.loads(body, object_pairs_hook=_unique,
                         parse_constant=lambda _: (_ for _ in ()).throw(Denied('Invalid JSON number')))
    except (ValueError, UnicodeError) as exc:
        raise Denied('Malformed request') from exc
    if type(req) is not dict:
        raise Denied('Invalid request schema')
    artifact = req.get('operation') in {'audit.lynis.artifact.manifest', 'audit.lynis.artifact.chunk'}
    expected_fields = FIELDS | ARTIFACT_FIELDS if artifact else FIELDS
    if set(req) != expected_fields:
        raise Denied('Invalid request schema')
    if type(req['schema']) is not int or req['schema'] != 1 or req['purpose'] != PURPOSE:
        raise Denied('Unsupported operation protocol')
    for name in ('request_id', 'controller_id', 'server_id', 'execution_id'):
        _uuid(req[name])
    if req['controller_id'] != policy['controller_id'] or req['server_id'] != policy['server_id']:
        raise Denied('Unauthorized controller or server')
    if type(req['operation']) is not str or req['operation'] not in OPERATIONS:
        raise Denied('Operation outside allowlist')
    if artifact:
        if (type(req['artifact_name']) is not str
                or req['artifact_name'] not in {'lynis.log', 'lynis-report.dat'}
                or type(req['chunk_index']) is not int
                or type(req['expected_sha256']) is not str
                or type(req['expected_size']) is not int):
            raise Denied('Invalid artifact request')
        if req['operation'] == 'audit.lynis.artifact.manifest':
            if (req['chunk_index'] != -1 or req['expected_size'] != 0
                    or req['expected_sha256'] != '0' * 64):
                raise Denied('Invalid artifact manifest request')
        elif (req['chunk_index'] < 0 or req['chunk_index'] >= 8192
              or not 0 < req['expected_size'] <= 32 * 1024 * 1024
              or len(req['expected_sha256']) != 64
              or any(c not in '0123456789abcdef' for c in req['expected_sha256'])):
            raise Denied('Invalid chunk request')
    if type(req['approved_install']) is not bool:
        raise Denied('Invalid consent')
    if req['approved_install'] != (req['operation'] == 'package.install.lynis'):
        raise Denied('Missing or excessive consent')
    if (type(req['nonce']) is not str or len(req['nonce']) != 48
            or any(c not in '0123456789abcdef' for c in req['nonce'])):
        raise Denied('Invalid nonce')
    issued = _time(req['issued_at'])
    expires = _time(req['expires_at'])
    if not (issued - timedelta(seconds=30) <= now < expires
            and issued < expires <= issued + timedelta(seconds=120)):
        raise Denied('Expired or invalid authorization window')
    if type(req['signature']) is not str:
        raise Denied('Invalid signature')
    return req


def _verify(req: dict[str, Any], public_key: str) -> None:
    try:
        key = base64.b64decode(public_key, validate=True)
        signature = base64.b64decode(req['signature'], validate=True)
        if len(key) != 32 or len(signature) != 64:
            raise Denied('Invalid signature size')
        unsigned = {k: v for k, v in req.items() if k != 'signature'}
        Ed25519PublicKey.from_public_bytes(key).verify(
            signature, DOMAIN + canonical(unsigned)
        )
    except (ValueError, InvalidSignature, binascii.Error) as exc:
        raise Denied('Invalid authorization signature') from exc


def authorize(body: bytes, state: Path, *, require_root: bool = True,
              now: datetime | None = None) -> dict[str, Any]:
    """Verify and spend signed intent exactly once; NEVER executes an action.

    Must run inside root broker after SO_PEERCRED validation. A signed intent
    alone never proves package provenance or authorizes arbitrary subprocesses.
    """
    import os

    if require_root and os.geteuid() != 0:
        raise Denied('Root broker required')
    policy = _policy(state, require_root=require_root)
    req = _parse(body, policy, now or datetime.now(timezone.utc))
    _verify(req, policy['controller_public_key'])
    _claim(state, req)  # shared P2 journal: replay-proof across operations
    return req
