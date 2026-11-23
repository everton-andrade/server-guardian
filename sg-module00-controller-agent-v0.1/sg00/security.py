"""Validation, persistence and signed message processing."""
from __future__ import annotations

import os
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import UUID, uuid4

from server_guardian_core.canonical import canonical_json
from server_guardian_core.models import (
    ExecutionStatus, Operation, RequestEnvelope, ResponseEnvelope,
)

from .identity import read_public, sign, verify
from .controllers import RegistryError, authorize
from .inventory import collect
from .evidence_chain import ManifestError, append, check

PROTOCOL_VERSION = '1.0'
MAX_REQUEST_BYTES = 65536
MAX_RESPONSE_BYTES = 65536
MAX_WINDOW_SECONDS = 120
MAX_FUTURE_SKEW_SECONDS = 30


class RejectedRequest(Exception):
    """Sanitized rejection; never echo raw client input."""


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _validate_request(
    request: RequestEnvelope,
    agent_public: dict[str, str],
    controller_public: dict[str, str],
    now: datetime,
) -> None:
    if request.protocol_version != PROTOCOL_VERSION:
        raise RejectedRequest('Unsupported protocol version')
    if request.server_id != UUID(agent_public['id']):
        raise RejectedRequest('Wrong target server')
    if request.controller_id != UUID(controller_public['id']):
        raise RejectedRequest('Unknown controller')
    if request.operation != Operation.AUDIT or request.profile != 'general':
        raise RejectedRequest('Operation not permitted')
    if dict(request.parameters) != {}:
        raise RejectedRequest('Audit parameters not supported')
    if request.expires_at - request.issued_at > timedelta(seconds=MAX_WINDOW_SECONDS):
        raise RejectedRequest('Excessive validity window')
    if request.issued_at > now + timedelta(seconds=MAX_FUTURE_SKEW_SECONDS):
        raise RejectedRequest('Request issued in future')
    if now >= request.expires_at:
        raise RejectedRequest('Expired request')
    if not verify(canonical_json(request, omit_signature=True),
                  request.signature, controller_public):
        raise RejectedRequest('Invalid controller signature')


def _claim_once(state: Path, request_id: str, nonce: str) -> None:
    db_path = state / 'replay.sqlite3'
    connection = sqlite3.connect(str(db_path), timeout=10, isolation_level=None)
    db_path.chmod(0o600)
    try:
        connection.execute('PRAGMA busy_timeout=10000')
        connection.execute('PRAGMA journal_mode=DELETE')
        connection.execute('BEGIN IMMEDIATE')
        connection.execute('CREATE TABLE IF NOT EXISTS seen ('
                           'request_id TEXT PRIMARY KEY, nonce TEXT UNIQUE NOT NULL, '
                           'seen_at INTEGER NOT NULL)')
        cutoff = int(_utc_now().timestamp()) - 86400
        connection.execute('DELETE FROM seen WHERE seen_at < ?', (cutoff,))
        try:
            connection.execute('INSERT INTO seen VALUES (?, ?, ?)',
                               (request_id, nonce, int(_utc_now().timestamp())))
        except sqlite3.IntegrityError as error:
            raise RejectedRequest('Replay detected') from error
        connection.commit()
    except BaseException:
        connection.rollback()
        raise
    finally:
        connection.close()


def process(state: Path, body: bytes) -> bytes:
    if not body or len(body) > MAX_REQUEST_BYTES:
        raise RejectedRequest('Invalid request size')
    try:
        request = RequestEnvelope.model_validate_json(body, strict=True)
    except (ValueError, TypeError) as error:
        raise RejectedRequest('Malformed request') from error
    public = read_public(state / 'identity.json', 'agent')
    if request.operation != Operation.AUDIT:
        raise RejectedRequest('Operation not permitted')
    try:
        authorized = authorize(state, str(request.controller_id), request.operation.value)
    except RegistryError as error:
        raise RejectedRequest(str(error)) from error
    _validate_request(request, public, authorized, _utc_now())
    _claim_once(state, str(request.request_id), request.nonce)
    started = _utc_now()
    inventory = collect()
    manifest, manifest_hash = append(state, str(request.request_id),
                                     str(request.server_id), inventory)
    result = {'inventory': inventory, 'evidence_manifest': manifest}
    response_unsigned = ResponseEnvelope(
        protocol_version=PROTOCOL_VERSION,
        response_id=uuid4(),
        request_id=request.request_id,
        server_id=request.server_id,
        agent_version='0.1.0',
        started_at=started,
        completed_at=_utc_now(),
        status=ExecutionStatus.SUCCESS,
        result=result,
        evidence_manifest_hash=manifest_hash,
        signature='pending',
    )
    response = response_unsigned.model_copy(update={
        'signature': sign(canonical_json(response_unsigned, omit_signature=True), state)
    })
    output = canonical_json(response)
    if len(output) > MAX_RESPONSE_BYTES:
        raise RejectedRequest('Response too large')
    return output


def request_new(controller_state: Path, agent_doc: dict[str, str]) -> RequestEnvelope:
    controller_doc = read_public(controller_state / 'identity.json', 'controller')
    issued = _utc_now()
    unsigned = RequestEnvelope(
        protocol_version=PROTOCOL_VERSION,
        request_id=uuid4(),
        controller_id=UUID(controller_doc['id']),
        server_id=UUID(agent_doc['id']),
        operation=Operation.AUDIT,
        profile='general',
        parameters={},
        issued_at=issued,
        expires_at=issued + timedelta(seconds=90),
        nonce=os.urandom(24).hex(),
        signature='pending',
    )
    return unsigned.model_copy(update={
        'signature': sign(canonical_json(unsigned, omit_signature=True), controller_state)
    })


def verify_response(data: bytes, request: RequestEnvelope,
                    agent_doc: dict[str, str]) -> dict[str, str]:
    if not data or len(data) > MAX_RESPONSE_BYTES:
        raise RejectedRequest('Invalid response size')
    try:
        response = ResponseEnvelope.model_validate_json(data, strict=True)
    except (ValueError, TypeError) as error:
        raise RejectedRequest('Invalid response schema') from error
    if (response.protocol_version != PROTOCOL_VERSION
            or response.request_id != request.request_id
            or response.server_id != request.server_id
            or response.status != ExecutionStatus.SUCCESS
            or response.completed_at is None):
        raise RejectedRequest('Response does not match request')
    if not verify(canonical_json(response, omit_signature=True),
                  response.signature, agent_doc):
        raise RejectedRequest('Invalid agent signature')
    content = response.model_dump(mode='json')
    result = content['result']
    try:
        check(result.get('evidence_manifest'), content['evidence_manifest_hash'],
              result.get('inventory'), str(request.request_id),
              str(request.server_id), agent_doc)
    except (ManifestError, ValueError, TypeError) as error:
        raise RejectedRequest('Invalid signed evidence manifest') from error
    return content
