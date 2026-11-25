"""SG03 read-only authorization using the existing P2 trust and replay ledger."""
from __future__ import annotations

import base64
import binascii
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from p2_signed_policy import Denied, _claim, _policy, _uuid, canonical
from sg00_sysctl_read import PARAMETERS

PURPOSE = 'sg00.sysctl-read-authorization.v1'
OPERATION = 'SG03_SYSCTL_READ_V1'
DOMAIN = b'server-guardian/sg03/sysctl-read/authorization/v1\0'
FIELDS = frozenset({'schema', 'purpose', 'operation', 'parameter',
                    'request_id', 'execution_id', 'controller_id', 'server_id',
                    'issued_at', 'expires_at', 'nonce', 'signature'})
MAX_REQUEST = 4096


def unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise Denied('Duplicate field')
        result[key] = value
    return result


def _timestamp(value: object) -> datetime:
    if type(value) is not str or not value.endswith('Z'):
        raise Denied('Invalid time')
    try:
        result = datetime.fromisoformat(value[:-1] + '+00:00')
    except ValueError as exc:
        raise Denied('Invalid time') from exc
    if result.utcoffset() != timedelta(0):
        raise Denied('Invalid timezone')
    return result


def _validate(request: dict[str, Any], policy: dict[str, str], now: datetime, *,
              purpose: str = PURPOSE, operations=(OPERATION,), parameters=PARAMETERS) -> None:
    if set(request) != FIELDS or type(request['schema']) is not int:
        raise Denied('Invalid sysctl request')
    if request['schema'] != 1 or request['purpose'] != purpose:
        raise Denied('Unsupported sysctl protocol')
    if request['operation'] not in operations:
        raise Denied('Unsupported sysctl operation')
    if type(request['parameter']) is not str or request['parameter'] not in parameters:
        raise Denied('Forbidden sysctl parameter')
    for name in ('request_id', 'execution_id', 'controller_id', 'server_id'):
        _uuid(request[name])
    if (request['controller_id'] != policy['controller_id']
            or request['server_id'] != policy['server_id']):
        raise Denied('Identity mismatch')
    nonce = request['nonce']
    if (type(nonce) is not str or len(nonce) != 48
            or any(c not in '0123456789abcdef' for c in nonce)):
        raise Denied('Invalid nonce')
    issued = _timestamp(request['issued_at'])
    expires = _timestamp(request['expires_at'])
    if not (issued - timedelta(seconds=30) <= now < expires
            and issued < expires <= issued + timedelta(seconds=120)):
        raise Denied('Expired request')
    if type(request['signature']) is not str:
        raise Denied('Invalid signature')


def _check_signature(request: dict[str, Any], key_b64: str, domain: bytes = DOMAIN) -> None:
    try:
        public = base64.b64decode(key_b64, validate=True)
        signature = base64.b64decode(request['signature'], validate=True)
        if len(public) != 32 or len(signature) != 64:
            raise Denied('Invalid key or signature')
        unsigned = {key: value for key, value in request.items()
                    if key != 'signature'}
        Ed25519PublicKey.from_public_bytes(public).verify(
            signature, domain + canonical(unsigned))
    except (InvalidSignature, ValueError, binascii.Error) as exc:
        raise Denied('Signature rejected') from exc


def authorize(
    body: bytes, root: Path, *, require_root: bool = True,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Verify identity, signed scope, expiry, and spend nonce before reading."""
    if require_root and os.geteuid() != 0:
        raise Denied('Root broker required')
    if type(body) is not bytes or not 0 < len(body) <= MAX_REQUEST:
        raise Denied('Invalid envelope size')
    try:
        request = json.loads(body, object_pairs_hook=unique_object,
                             parse_constant=lambda _: (_ for _ in ()).throw(
                                 Denied('Invalid number')))
    except Denied:
        raise
    except (ValueError, UnicodeError) as exc:
        raise Denied('Invalid JSON') from exc
    if type(request) is not dict:
        raise Denied('Expected JSON object')
    policy = _policy(root, require_root=require_root)
    _validate(request, policy, now or datetime.now(timezone.utc))
    _check_signature(request, policy['controller_public_key'])
    _claim(root, request)
    return request
