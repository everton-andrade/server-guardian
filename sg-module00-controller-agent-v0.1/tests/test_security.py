"""Cryptographic and replay regression tests."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

import pytest

from server_guardian_core.canonical import canonical_json
from server_guardian_core.models import Operation
from sg00.identity import identity_create, sign
from sg00.security import (
    RejectedRequest, _claim_once, process, request_new, verify_response,
)


@pytest.fixture
def states(tmp_path: Path) -> tuple[Path, Path, dict[str, str]]:
    controller = tmp_path / 'controller'
    agent = tmp_path / 'agent'
    public = identity_create(controller, 'controller')
    identity_create(agent, 'agent')
    (agent / 'controller.json').write_text(json.dumps(public))
    agent_public = json.loads((agent / 'identity.json').read_text())
    return controller, agent, agent_public


def test_roundtrip(states: tuple[Path, Path, dict[str, str]]) -> None:
    controller, agent, agent_public = states
    request = request_new(controller, agent_public)
    response = verify_response(process(agent, canonical_json(request)),
                               request, agent_public)
    assert response['result']['inventory']['kernel']


def test_replay_rejected(states: tuple[Path, Path, dict[str, str]]) -> None:
    controller, agent, agent_public = states
    request = request_new(controller, agent_public)
    process(agent, canonical_json(request))
    with pytest.raises(RejectedRequest, match='Replay'):
        process(agent, canonical_json(request))


def test_replay_persists(states: tuple[Path, Path, dict[str, str]]) -> None:
    _, agent, _ = states
    _claim_once(agent, str(uuid4()), 'nonce-a')
    with pytest.raises(RejectedRequest, match='Replay'):
        _claim_once(agent, str(uuid4()), 'nonce-a')


def test_signature_tampering(states: tuple[Path, Path, dict[str, str]]) -> None:
    controller, agent, agent_public = states
    request = request_new(controller, agent_public)
    bad = request.model_copy(update={'nonce': 'tampered'})
    with pytest.raises(RejectedRequest, match='signature'):
        process(agent, canonical_json(bad))


def test_operation_blocked(states: tuple[Path, Path, dict[str, str]]) -> None:
    controller, agent, agent_public = states
    request = request_new(controller, agent_public)
    modified = request.model_copy(update={'operation': Operation.APPLY})
    modified = modified.model_copy(update={
        'signature': sign(canonical_json(modified, omit_signature=True), controller)
    })
    with pytest.raises(RejectedRequest, match='Operation not permitted'):
        process(agent, canonical_json(modified))


def test_expired_blocked(states: tuple[Path, Path, dict[str, str]]) -> None:
    controller, agent, agent_public = states
    request = request_new(controller, agent_public)
    issued = datetime.now(timezone.utc) - timedelta(minutes=4)
    modified = request.model_copy(update={
        'issued_at': issued, 'expires_at': issued + timedelta(seconds=90)
    })
    modified = modified.model_copy(update={
        'signature': sign(canonical_json(modified, omit_signature=True), controller)
    })
    with pytest.raises(RejectedRequest, match='Expired'):
        process(agent, canonical_json(modified))


def test_unknown_controller_rejected(states: tuple[Path, Path, dict[str, str]]) -> None:
    controller, agent, agent_public = states
    request = request_new(controller, agent_public)
    modified = request.model_copy(update={'controller_id': uuid4()})
    with pytest.raises(RejectedRequest, match='Unknown controller'):
        process(agent, canonical_json(modified))


def test_response_tamper(states: tuple[Path, Path, dict[str, str]]) -> None:
    controller, agent, agent_public = states
    request = request_new(controller, agent_public)
    reply = json.loads(process(agent, canonical_json(request)))
    reply['result']['inventory']['kernel'] = 'forged'
    with pytest.raises(RejectedRequest, match='signature'):
        verify_response(json.dumps(reply).encode(), request, agent_public)


def test_reject_oversize(states: tuple[Path, Path, dict[str, str]]) -> None:
    _, agent, _ = states
    with pytest.raises(RejectedRequest, match='size'):
        process(agent, b'x' * 65537)


def test_invalid_base64_signature_rejected(
    states: tuple[Path, Path, dict[str, str]]
) -> None:
    controller, agent, agent_public = states
    request = request_new(controller, agent_public)
    modified = request.model_copy(update={'signature': 'not-base64!'})
    with pytest.raises(RejectedRequest, match='signature'):
        process(agent, canonical_json(modified))


def test_database_private(
    states: tuple[Path, Path, dict[str, str]]
) -> None:
    _, agent, _ = states
    _claim_once(agent, str(uuid4()), 'unique-nonce')
    assert (agent / 'replay.sqlite3').stat().st_mode & 0o077 == 0


def test_future_request_rejected(
    states: tuple[Path, Path, dict[str, str]]
) -> None:
    controller, agent, agent_public = states
    request = request_new(controller, agent_public)
    issued = datetime.now(timezone.utc) + timedelta(minutes=4)
    modified = request.model_copy(update={
        'issued_at': issued, 'expires_at': issued + timedelta(seconds=90)
    })
    modified = modified.model_copy(update={
        'signature': sign(canonical_json(modified, omit_signature=True), controller)
    })
    with pytest.raises(RejectedRequest, match='future'):
        process(agent, canonical_json(modified))
