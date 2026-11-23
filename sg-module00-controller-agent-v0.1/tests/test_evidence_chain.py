"""Stage 8: signed manifests and hash chaining without privileged changes."""
from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from server_guardian_core.canonical import canonical_json
from sg00.evidence_chain import GENESIS, ManifestError, check, digest
from sg00.identity import identity_create, sign
from sg00.security import RejectedRequest, process, request_new, verify_response


@pytest.fixture
def state(tmp_path: Path):
    controller = tmp_path / 'controller'
    agent = tmp_path / 'agent'
    doc = identity_create(controller, 'controller')
    public = identity_create(agent, 'agent')
    (agent / 'controller.json').write_text(json.dumps(doc))
    return controller, agent, public


def obtain(state):
    controller, agent, public = state
    req = request_new(controller, public)
    return req, verify_response(process(agent, canonical_json(req)), req, public)


def test_signed_chain_and_consistency(state):
    first_req, first = obtain(state)
    second_req, second = obtain(state)
    a = first['result']['evidence_manifest']
    b = second['result']['evidence_manifest']
    assert a['sequence'] == 1 and a['previous_hash'] == GENESIS
    assert b['sequence'] == 2
    assert b['previous_hash'] == first['evidence_manifest_hash']
    assert first['evidence_manifest_hash'] == digest(a)
    assert first['request_id'] == a['request_id'] == str(first_req.request_id)
    assert second['request_id'] == b['request_id'] == str(second_req.request_id)
    assert (state[1] / 'evidence-chain.sqlite3').stat().st_mode & 0o077 == 0


def test_tampered_manifest_rejected(state):
    _, response = obtain(state)
    manifest = dict(response['result']['evidence_manifest'])
    manifest['inventory_sha256'] = 'f' * 64
    with pytest.raises(ManifestError):
        check(manifest, response['evidence_manifest_hash'],
              response['result']['inventory'], response['request_id'],
              response['server_id'], state[2])


def test_unsigned_manifest_swap_rejected_even_with_resigned_response(state):
    request, response = obtain(state)
    response['result']['evidence_manifest']['sequence'] += 1
    response['result']['evidence_manifest']['previous_hash'] = '1' * 64
    response['evidence_manifest_hash'] = digest(response['result']['evidence_manifest'])
    # This simulates an Agent-response signature that covers tampered metadata:
    from server_guardian_core.models import ResponseEnvelope
    model = ResponseEnvelope.model_validate_json(json.dumps(response))
    response['signature'] = sign(canonical_json(model, omit_signature=True), state[1])
    with pytest.raises(RejectedRequest, match='manifest'):
        verify_response(json.dumps(response).encode(), request, state[2])


def test_inventory_substitution_detected(state):
    request, response = obtain(state)
    response['result']['inventory']['kernel'] = 'substituted'
    from server_guardian_core.models import ResponseEnvelope
    model = ResponseEnvelope.model_validate_json(json.dumps(response))
    response['signature'] = sign(canonical_json(model, omit_signature=True), state[1])
    with pytest.raises(RejectedRequest, match='manifest'):
        verify_response(json.dumps(response).encode(), request, state[2])


def test_concurrent_chain_has_no_gaps(state):
    def run(_):
        return obtain(state)[1]
    with ThreadPoolExecutor(max_workers=5) as pool:
        responses = list(pool.map(run, range(8)))
    numbers = sorted(r['result']['evidence_manifest']['sequence'] for r in responses)
    assert numbers == list(range(1, 9))
    by_sequence = {r['result']['evidence_manifest']['sequence']: r for r in responses}
    for n in range(2, 9):
        assert by_sequence[n]['result']['evidence_manifest']['previous_hash'] == (
            by_sequence[n-1]['evidence_manifest_hash'])


def test_rejected_request_not_appended(state):
    request, response = obtain(state)
    with pytest.raises(RejectedRequest, match='Replay'):
        process(state[1], canonical_json(request))
    assert obtain(state)[1]['result']['evidence_manifest']['sequence'] == 2


def test_manifest_persists_across_process_like_reopen(state):
    obtain(state)
    # SQLite reopens on every request (and thus also after VM restart).
    assert obtain(state)[1]['result']['evidence_manifest']['sequence'] == 2
