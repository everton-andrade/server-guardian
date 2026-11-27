"""Strict, lab-only signed authorization for the fixed-target P2 broker.

This is deliberately a separate authorization layer, not a privileged SSH
entry point. All state supplied by the installer must be root-owned.
"""
from __future__ import annotations

import base64
import binascii
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import sqlite3
import stat
from typing import Any
from uuid import UUID

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

ACTIONS = frozenset({'prepare', 'apply', 'recover', 'status', 'unresolved'})
PAYLOADS = frozenset({'lab_alpha', 'lab_beta'})
FIELDS = frozenset({'schema', 'request_id', 'controller_id', 'server_id',
                    'action', 'payload', 'txid', 'issued_at', 'expires_at',
                    'nonce', 'signature'})
MAX_SIZE = 4096


class Denied(ValueError):
    """Authorization failed, without exposing request contents."""


def canonical(value: dict[str, Any]) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=False, allow_nan=False).encode('utf-8')


def _parse_time(raw: object) -> datetime:
    if not isinstance(raw, str) or not raw.endswith('Z'):
        raise Denied('Invalid timestamp')
    try:
        value = datetime.fromisoformat(raw[:-1] + '+00:00')
    except ValueError as exc:
        raise Denied('Invalid timestamp') from exc
    return value


def _uuid(raw: object) -> str:
    if not isinstance(raw, str):
        raise Denied('Invalid UUID')
    try:
        value = UUID(raw)
    except ValueError as exc:
        raise Denied('Invalid UUID') from exc
    if str(value) != raw:
        raise Denied('Noncanonical UUID')
    return raw


def _safe_file(path: Path, *, owner_uid: int = 0) -> None:
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_uid != owner_uid:
        raise Denied('Untrusted policy file')
    if info.st_mode & 0o022:
        raise Denied('Writable policy file')


def _policy(root: Path, *, require_root: bool) -> dict[str, str]:
    policy_path = root / 'p2-policy.json'
    if require_root:
        _safe_file(policy_path)
        directory = root.lstat()
        if (not stat.S_ISDIR(directory.st_mode) or directory.st_uid != 0
                or stat.S_IMODE(directory.st_mode) != 0o700):
            raise Denied('Untrusted broker state')
    policy = json.loads(policy_path.read_text(encoding='utf-8'))
    if set(policy) != {'controller_id', 'controller_public_key', 'server_id'}:
        raise Denied('Invalid policy document')
    _uuid(policy['controller_id'])
    _uuid(policy['server_id'])
    return policy


def _validate_fields(request: Any, policy: dict[str, str], now: datetime) -> None:
    if not isinstance(request, dict) or set(request) != FIELDS:
        raise Denied('Invalid request schema')
    if type(request['schema']) is not int or request['schema'] != 1:
        raise Denied('Unsupported schema')
    _uuid(request['request_id'])
    if (_uuid(request['controller_id']) != policy['controller_id']
            or _uuid(request['server_id']) != policy['server_id']):
        raise Denied('Unauthorized identity or destination')
    action = request['action']
    if not isinstance(action, str) or action not in ACTIONS:
        raise Denied('Unapproved action')
    payload = request['payload']
    txid = request['txid']
    if action in {'prepare', 'apply'}:
        if not isinstance(payload, str) or payload not in PAYLOADS:
            raise Denied('Unapproved payload')
    elif payload is not None:
        raise Denied('Unexpected payload')
    if action in {'apply', 'status'}:
        _uuid(txid)
    elif txid is not None:
        raise Denied('Unexpected transaction ID')
    nonce = request['nonce']
    if (not isinstance(nonce, str) or len(nonce) != 48
            or any(ch not in '0123456789abcdef' for ch in nonce)):
        raise Denied('Invalid nonce')
    issued = _parse_time(request['issued_at'])
    expires = _parse_time(request['expires_at'])
    if not (issued - timedelta(seconds=30) <= now < expires
            and issued < expires <= issued + timedelta(seconds=120)):
        raise Denied('Expired or invalid validity window')
    if not isinstance(request['signature'], str):
        raise Denied('Invalid signature type')


def _verify(request: dict[str, Any], key_b64: str) -> None:
    try:
        key = base64.b64decode(key_b64, validate=True)
        signature = base64.b64decode(request['signature'], validate=True)
        if len(key) != 32 or len(signature) != 64:
            raise Denied('Invalid signature size')
        message = canonical({k: v for k, v in request.items() if k != 'signature'})
        Ed25519PublicKey.from_public_bytes(key).verify(signature, message)
    except (ValueError, InvalidSignature, binascii.Error) as exc:
        raise Denied('Invalid signature') from exc


def _claim(root: Path, request: dict[str, Any]) -> None:
    db_path = root / 'p2-authorizations.sqlite3'
    if db_path.is_symlink():
        raise Denied('Unsafe replay database')
    if db_path.exists():
        _safe_file(db_path, owner_uid=os.geteuid())
        if stat.S_IMODE(db_path.stat().st_mode) != 0o600:
            raise Denied('Unsafe replay database permissions')
    connection = sqlite3.connect(str(db_path), isolation_level=None, timeout=10)
    try:
        db_path.chmod(0o600)
        connection.execute('PRAGMA busy_timeout=10000')
        connection.execute('BEGIN IMMEDIATE')
        connection.execute('CREATE TABLE IF NOT EXISTS consumed ('
                           'request_id TEXT PRIMARY KEY, nonce TEXT UNIQUE NOT NULL)')
        try:
            connection.execute('INSERT INTO consumed VALUES (?, ?)',
                               (request['request_id'], request['nonce']))
        except sqlite3.IntegrityError as exc:
            raise Denied('Authorization replay') from exc
        connection.commit()
    except BaseException:
        connection.rollback()
        raise
    finally:
        connection.close()


def authorize(body: bytes, root: Path, *, require_root: bool = True,
              now: datetime | None = None) -> dict[str, Any]:
    """Verify signature and spend authorization once BEFORE any broker action."""
    if require_root and os.geteuid() != 0:
        raise Denied('Root-required gateway')
    if not body or len(body) > MAX_SIZE:
        raise Denied('Invalid request length')
    try:
        request = json.loads(body)
    except (ValueError, UnicodeError) as exc:
        raise Denied('Invalid JSON') from exc
    policy = _policy(root, require_root=require_root)
    _validate_fields(request, policy, now or datetime.now(timezone.utc))
    _verify(request, policy['controller_public_key'])
    _claim(root, request)
    return request
