"""Stage 1 security regressions, isolated from the running Vagrant VM."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

import pytest

from server_guardian_core.canonical import canonical_json
from server_guardian_core.models import Operation
from sg00.identity import identity_create, sign
from sg00.security import RejectedRequest, process, request_new, verify_response


@pytest.fixture
def setup(tmp_path: Path) -> tuple[Path, Path, dict[str, str]]:
    controller = tmp_path / 'controller'
    agent = tmp_path / 'agent'
    authorized = identity_create(controller, 'controller')
    identity_create(agent, 'agent')
    (agent / 'controller.json').write_text(json.dumps(authorized))
    agent_public = json.loads((agent / 'identity.json').read_text())
    return controller, agent, agent_public


def resign(request, controller: Path):
    unsigned = request.model_copy(update={'signature': 'pending'})
    return unsigned.model_copy(update={
        'signature': sign(canonical_json(unsigned, omit_signature=True), controller)
    })


def test_legitimate_audit(setup):
    controller, agent, public = setup
    request = request_new(controller, public)
    result = verify_response(process(agent, canonical_json(request)), request, public)
    assert result['status'] == 'success'
    assert result['request_id'] == str(request.request_id)


def test_invalid_signature(setup):
    controller, agent, public = setup
    request = request_new(controller, public)
    modified = request.model_copy(update={'nonce': os.urandom(24).hex()})
    with pytest.raises(RejectedRequest, match='signature'):
        process(agent, canonical_json(modified))


def test_unrecognized_controller_with_valid_signature(setup, tmp_path):
    _, agent, public = setup
    stranger = tmp_path / 'stranger'
    identity_create(stranger, 'controller')
    request = request_new(stranger, public)
    with pytest.raises(RejectedRequest, match='Unknown controller'):
        process(agent, canonical_json(request))


def test_replay_survives_process_restart(setup):
    controller, agent, public = setup
    request = request_new(controller, public)
    body = canonical_json(request)
    process(agent, body)
    # A second call opens a new SQLite connection, as a restarted agent does.
    with pytest.raises(RejectedRequest, match='Replay'):
        process(agent, body)
    assert (agent / 'replay.sqlite3').is_file()


def test_expired_signed_request(setup):
    controller, agent, public = setup
    request = request_new(controller, public)
    issued = datetime.now(timezone.utc) - timedelta(minutes=5)
    expired = resign(request.model_copy(update={
        'issued_at': issued, 'expires_at': issued + timedelta(seconds=90)
    }), controller)
    with pytest.raises(RejectedRequest, match='Expired'):
        process(agent, canonical_json(expired))


def test_tampered_signed_response(setup):
    controller, agent, public = setup
    request = request_new(controller, public)
    response = json.loads(process(agent, canonical_json(request)))
    response['result']['inventory']['kernel'] = 'fake-kernel'
    with pytest.raises(RejectedRequest, match='signature'):
        verify_response(json.dumps(response).encode(), request, public)


def test_apply_denied_even_if_signed(setup):
    controller, agent, public = setup
    request = request_new(controller, public)
    denied = resign(request.model_copy(update={'operation': Operation.APPLY}), controller)
    with pytest.raises(RejectedRequest, match='Operation not permitted'):
        process(agent, canonical_json(denied))


def test_concurrent_duplicate_request_executes_once(setup):
    controller, agent, public = setup
    request = request_new(controller, public)
    body = canonical_json(request)

    def attempt(_):
        try:
            process(agent, body)
            return 'accepted'
        except RejectedRequest as exc:
            return str(exc)

    with ThreadPoolExecutor(max_workers=8) as executor:
        results = list(executor.map(attempt, range(8)))
    assert results.count('accepted') == 1
    assert results.count('Replay detected') == 7


def test_wrong_target_rejected(setup):
    controller, agent, public = setup
    request = request_new(controller, public)
    wrong = resign(request.model_copy(update={'server_id': uuid4()}), controller)
    with pytest.raises(RejectedRequest, match='Wrong target'):
        process(agent, canonical_json(wrong))


def test_malformed_request_rejected(setup):
    _, agent, _ = setup
    with pytest.raises(RejectedRequest, match='Malformed'):
        process(agent, b'{invalid-json')


def test_agent_cli_no_traceback_on_bad_input(setup):
    _, agent, _ = setup
    completed = subprocess.run(
        [sys.executable, '-m', 'sg00.agent', '--state', str(agent)],
        input=b'{invalid-json', capture_output=True, timeout=10, check=False,
    )
    assert completed.returncode != 0
    assert completed.stdout == b''
    assert b'Traceback' not in completed.stderr


def test_agent_cli_signed_roundtrip(setup):
    controller, agent, public = setup
    request = request_new(controller, public)
    completed = subprocess.run(
        [sys.executable, '-m', 'sg00.agent', '--state', str(agent)],
        input=canonical_json(request), capture_output=True, timeout=10, check=False,
    )
    assert completed.returncode == 0, completed.stderr.decode()
    verify_response(completed.stdout.strip(), request, public)
