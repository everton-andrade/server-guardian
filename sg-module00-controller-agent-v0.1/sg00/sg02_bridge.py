"""M00 SG02 evidence signing boundary; no privileged OS modifications."""
from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

from .controllers import RegistryError, authorize
from .identity import read_public, sign, verify

DOMAIN_REQUEST = b"server-guardian/sg02/sign-request/v1\0"
DOMAIN_EVIDENCE = b"server-guardian/sg02/evidence/v1\0"
DOMAIN_RECEIPT = b"server-guardian/sg02/broker-receipt/v1\0"
GENESIS = '0' * 64
HASH = re.compile(r'[0-9a-f]{64}\Z')
FIELDS = {'schema', 'type', 'request_id', 'controller_id', 'server_id',
          'execution_id', 'manifest_sha256', 'before_sha256',
          'after_sha256', 'comparison_sha256', 'issued_at', 'expires_at',
          'nonce', 'signature'}
RECEIPT_FIELDS = {'schema', 'issuer', 'transaction_id', 'authorization_id',
                  'controller_id', 'server_id', 'path', 'operation',
                  'before_sha256', 'after_sha256', 'outcome', 'signature'}


class SG02Denied(ValueError):
    """Rejected SG02 request/receipt; output never includes sensitive content."""


def canonical(value: dict[str, Any]) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=False, allow_nan=False).encode('utf-8')


def digest(value: dict[str, Any]) -> str:
    return hashlib.sha256(canonical(value)).hexdigest()


def _uuid(value: Any) -> str:
    try:
        if not isinstance(value, str) or str(UUID(value)) != value:
            raise ValueError('Invalid UUID')
    except (TypeError, ValueError, AttributeError) as exc:
        raise SG02Denied('Invalid UUID') from exc
    return value


def _hash(value: Any) -> str:
    if not isinstance(value, str) or not HASH.fullmatch(value):
        raise SG02Denied('Invalid SHA-256')
    return value


def _time(value: Any) -> datetime:
    if not isinstance(value, str) or not value.endswith('Z'):
        raise SG02Denied('Invalid timestamp')
    try:
        result = datetime.fromisoformat(value[:-1] + '+00:00')
    except ValueError as exc:
        raise SG02Denied('Invalid timestamp') from exc
    if result.utcoffset() != timedelta(0):
        raise SG02Denied('Non-UTC timestamp')
    return result


def _unsigned(value: dict[str, Any]) -> dict[str, Any]:
    return {key: data for key, data in value.items() if key != 'signature'}


def _validate_request(request: Any, now: datetime) -> None:
    if not isinstance(request, dict) or set(request) != FIELDS:
        raise SG02Denied('Invalid request fields')
    if type(request['schema']) is not int or request['schema'] != 1:
        raise SG02Denied('Invalid schema')
    if request['type'] != 'sg02.evidence-manifest.v1':
        raise SG02Denied('Evidence type denied')
    for name in ('request_id', 'controller_id', 'server_id', 'execution_id'):
        _uuid(request[name])
    for name in ('manifest_sha256', 'before_sha256', 'after_sha256',
                 'comparison_sha256'):
        _hash(request[name])
    if (not isinstance(request['nonce'], str)
            or not re.fullmatch('[0-9a-f]{48}', request['nonce'])):
        raise SG02Denied('Invalid nonce')
    if not isinstance(request['signature'], str):
        raise SG02Denied('Invalid signature')
    issued, expires = _time(request['issued_at']), _time(request['expires_at'])
    if not (issued - timedelta(seconds=30) <= now < expires
            and issued < expires <= issued + timedelta(seconds=120)):
        raise SG02Denied('Request outside validity window')
    if len(canonical(request)) > 4096:
        raise SG02Denied('Request too large')


def make_request(controller_state: Path, server_id: str, execution_id: str,
                 manifest_sha256: str, before_sha256: str, after_sha256: str,
                 comparison_sha256: str) -> dict[str, Any]:
    """Controller creates a tightly scoped signed request, never a raw sign call."""
    controller = read_public(controller_state / 'identity.json', 'controller')
    now = datetime.now(timezone.utc)
    unsigned = {
        'schema': 1, 'type': 'sg02.evidence-manifest.v1',
        'request_id': str(uuid4()), 'controller_id': controller['id'],
        'server_id': _uuid(server_id), 'execution_id': _uuid(execution_id),
        'manifest_sha256': _hash(manifest_sha256),
        'before_sha256': _hash(before_sha256),
        'after_sha256': _hash(after_sha256),
        'comparison_sha256': _hash(comparison_sha256),
        'issued_at': now.isoformat().replace('+00:00', 'Z'),
        'expires_at': (now + timedelta(seconds=90)).isoformat().replace('+00:00', 'Z'),
        'nonce': os.urandom(24).hex(),
    }
    return dict(unsigned, signature=sign(DOMAIN_REQUEST + canonical(unsigned),
                                         controller_state))


def issue(state: Path, request: dict[str, Any]) -> dict[str, Any]:
    """Agent-side API; call only from authenticated/restricted Agent dispatcher."""
    _validate_request(request, datetime.now(timezone.utc))
    agent = read_public(state / 'identity.json', 'agent')
    if request['server_id'] != agent['id']:
        raise SG02Denied('Wrong server')
    try:
        controller = authorize(state, request['controller_id'], 'audit')
    except (RegistryError, ValueError) as exc:
        raise SG02Denied('Controller denied') from exc
    if not verify(DOMAIN_REQUEST + canonical(_unsigned(request)),
                  request['signature'], controller):
        raise SG02Denied('Invalid Controller signature')
    db_path = state / 'sg02-evidence.sqlite3'
    if db_path.is_symlink():
        raise SG02Denied('Unsafe journal path')
    db = sqlite3.connect(str(db_path), isolation_level=None, timeout=15)
    try:
        db_path.chmod(0o600)
        db.execute('PRAGMA busy_timeout=15000')
        db.execute('PRAGMA synchronous=FULL')
        db.execute('BEGIN IMMEDIATE')
        db.execute('CREATE TABLE IF NOT EXISTS signed ('
                   'sequence INTEGER PRIMARY KEY, request_id TEXT UNIQUE NOT NULL,'
                   'nonce TEXT UNIQUE NOT NULL, record_hash TEXT UNIQUE NOT NULL,'
                   'record_json BLOB NOT NULL)')
        prior = db.execute('SELECT sequence, record_hash FROM signed '
                           'ORDER BY sequence DESC LIMIT 1').fetchone()
        unsigned = {
            'schema': 1, 'type': 'sg02.evidence-manifest.v1',
            'sequence': prior[0] + 1 if prior else 1,
            'previous_hash': prior[1] if prior else GENESIS,
            'request_id': request['request_id'],
            'controller_id': request['controller_id'],
            'server_id': request['server_id'],
            'execution_id': request['execution_id'],
            'manifest_sha256': request['manifest_sha256'],
            'before_sha256': request['before_sha256'],
            'after_sha256': request['after_sha256'],
            'comparison_sha256': request['comparison_sha256'],
            'signed_at': datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z'),
        }
        record = dict(unsigned, signature=sign(DOMAIN_EVIDENCE + canonical(unsigned),
                                                state))
        record_hash = digest(record)
        try:
            db.execute('INSERT INTO signed VALUES (?, ?, ?, ?, ?)',
                       (record['sequence'], request['request_id'], request['nonce'],
                        record_hash, canonical(record)))
        except sqlite3.IntegrityError as exc:
            raise SG02Denied('Replay detected') from exc
        db.commit()
        return dict(record=record, record_sha256=record_hash)
    except BaseException:
        db.rollback()
        raise
    finally:
        db.close()


def verify_evidence(bundle: dict[str, Any], agent_public: dict[str, str],
                    expected: dict[str, str]) -> bool:
    """Independent offline check; caller must trust/pin agent_public externally."""
    if not isinstance(bundle, dict) or set(bundle) != {'record', 'record_sha256'}:
        return False
    record = bundle['record']
    fields = {'schema', 'type', 'sequence', 'previous_hash', 'request_id',
              'controller_id', 'server_id', 'execution_id', 'manifest_sha256',
              'before_sha256', 'after_sha256', 'comparison_sha256',
              'signed_at', 'signature'}
    if not isinstance(record, dict) or set(record) != fields:
        return False
    try:
        if (type(record['schema']) is not int or record['schema'] != 1
                or record['type'] != 'sg02.evidence-manifest.v1'
                or type(record['sequence']) is not int or record['sequence'] < 1):
            return False
        _hash(record['previous_hash'])
        _hash(bundle['record_sha256'])
        _time(record['signed_at'])
        for name in ('request_id', 'controller_id', 'server_id', 'execution_id'):
            _uuid(record[name])
        for name in ('manifest_sha256', 'before_sha256', 'after_sha256',
                     'comparison_sha256'):
            _hash(record[name])
        if (set(expected) != {'server_id', 'execution_id', 'manifest_sha256',
                              'before_sha256', 'after_sha256', 'comparison_sha256'}
                or any(record[k] != expected[k] for k in expected)
                or record['server_id'] != agent_public['id']):
            return False
        if record['sequence'] == 1 and record['previous_hash'] != GENESIS:
            return False
        return digest(record) == bundle['record_sha256'] and verify(
            DOMAIN_EVIDENCE + canonical(_unsigned(record)),
            record['signature'], agent_public)
    except (ValueError, TypeError, KeyError, OverflowError):
        return False


def classify_change(observed: dict[str, Any], receipt: dict[str, Any] | None,
                    broker_public: dict[str, str] | None) -> str:
    """Only pinned broker attestations prove authorization; declarations never do."""
    if observed.get('verifiable') is not True:
        return 'indeterminate'
    if receipt is None or broker_public is None:
        return 'observed_unattributed'
    if not isinstance(receipt, dict) or set(receipt) != RECEIPT_FIELDS:
        return 'observed_unattributed'
    try:
        if (type(receipt['schema']) is not int or receipt['schema'] != 1
                or receipt['issuer'] != 'sg00.privileged-broker.v1'
                or receipt['outcome'] != 'verified_success'):
            return 'observed_unattributed'
        for key in ('transaction_id', 'authorization_id', 'controller_id',
                    'server_id'):
            _uuid(receipt[key])
        for key in ('before_sha256', 'after_sha256'):
            _hash(receipt[key])
        if (receipt['operation'] not in {'create', 'modify', 'remove'}
                or not isinstance(receipt['path'], str)
                or not receipt['path'].startswith('/')
                or '\x00' in receipt['path']):
            return 'observed_unattributed'
        if not verify(DOMAIN_RECEIPT + canonical(_unsigned(receipt)),
                      receipt['signature'], broker_public):
            return 'observed_unattributed'
        scope = ('server_id', 'transaction_id', 'authorization_id',
                 'controller_id', 'path', 'operation', 'before_sha256',
                 'after_sha256')
        if any(observed.get(key) != receipt[key] for key in scope):
            return 'outside_authorized_scope'
        return 'authorized_executed'
    except (ValueError, TypeError, KeyError):
        return 'observed_unattributed'


def verify_chain(bundles: list[dict[str, Any]], agent_public: dict[str, str],
                 expected_items: list[dict[str, str]]) -> bool:
    """Verify consecutive linked records; first record must start at genesis."""
    if not bundles or len(bundles) != len(expected_items):
        return False
    previous = GENESIS
    for index, (bundle, expected) in enumerate(zip(bundles, expected_items), 1):
        if not verify_evidence(bundle, agent_public, expected):
            return False
        record = bundle['record']
        if record['sequence'] != index or record['previous_hash'] != previous:
            return False
        previous = bundle['record_sha256']
    return True
