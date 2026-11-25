"""Stage 7: revocation, rotation, persistence, compatibility and concurrency."""
from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from server_guardian_core.canonical import canonical_json
from sg00.controllers import RegistryError, authorize, enroll, load, revoke, rotate
from sg00.identity import identity_create
from sg00.security import RejectedRequest, process, request_new, verify_response


@pytest.fixture
def lab(tmp_path: Path):
    original = tmp_path / 'original'
    agent = tmp_path / 'agent'
    secondary = tmp_path / 'secondary'
    main_doc = identity_create(original, 'controller')
    agent_doc = identity_create(agent, 'agent')
    second_doc = identity_create(secondary, 'controller')
    (agent / 'controller.json').write_text(json.dumps(main_doc))
    enroll(agent, second_doc, ['audit'])
    return original, agent, secondary, agent_doc


def accepted(state: Path, agent: Path, agent_doc: dict) -> None:
    request = request_new(state, agent_doc)
    verify_response(process(agent, canonical_json(request)), request, agent_doc)


def test_revocation_blocks_signatures_and_survives_reload(lab):
    original, agent, secondary, agent_doc = lab
    accepted(secondary, agent, agent_doc)
    identity = json.loads((secondary / 'identity.json').read_text())
    revoke(agent, identity['id'])
    with pytest.raises(RejectedRequest, match='Controller revoked'):
        process(agent, canonical_json(request_new(secondary, agent_doc)))
    assert load(agent)['controllers'][identity['id']]['revoked'] is True
    revoke(agent, identity['id'])
    accepted(original, agent, agent_doc)
    with pytest.raises(RegistryError, match='cannot be overwritten'):
        enroll(agent, identity, ['audit'])


def test_rotation_replaces_key_preserving_permissions(lab, tmp_path):
    original, agent, secondary, agent_doc = lab
    previous = json.loads((secondary / 'identity.json').read_text())
    fresh = identity_create(tmp_path / 'rotated', 'controller')
    fresh['id'] = previous['id']
    (tmp_path / 'rotated' / 'identity.json').write_text(json.dumps(fresh))
    rotate(agent, fresh)
    with pytest.raises(RejectedRequest, match='Invalid controller signature'):
        process(agent, canonical_json(request_new(secondary, agent_doc)))
    accepted(tmp_path / 'rotated', agent, agent_doc)
    accepted(original, agent, agent_doc)
    assert load(agent)['controllers'][previous['id']]['permissions'] == ['audit']
    rotate(agent, fresh)


def test_revoked_cannot_rotate(lab, tmp_path):
    _, agent, secondary, _ = lab
    previous = json.loads((secondary / 'identity.json').read_text())
    fresh = identity_create(tmp_path / 'rotated', 'controller')
    fresh['id'] = previous['id']
    revoke(agent, previous['id'])
    with pytest.raises(RegistryError, match='revoked'):
        rotate(agent, fresh)


def test_rotation_unknown_rejected(lab, tmp_path):
    _, agent, _, _ = lab
    unknown = identity_create(tmp_path / 'unknown', 'controller')
    with pytest.raises(RegistryError, match='Unknown controller'):
        rotate(agent, unknown)


def test_schema6_compatible_and_audit_metadata(lab):
    _, agent, secondary, _ = lab
    identity = json.loads((secondary / 'identity.json').read_text())
    assert 'revoked' not in load(agent)['controllers'][identity['id']]
    revoke(agent, identity['id'])
    logfile = agent / 'controller-admin.jsonl'
    lines = [json.loads(line) for line in logfile.read_text().splitlines()]
    assert [line['action'] for line in lines] == ['enroll', 'revoke']
    assert not any('public_key' in line for line in lines)
    assert logfile.stat().st_mode & 0o077 == 0
    assert (agent / 'controllers.json').stat().st_mode & 0o077 == 0


def test_concurrent_enroll_keeps_all_entries(lab, tmp_path):
    _, agent, _, _ = lab
    identities = [identity_create(tmp_path / f'c-{i}', 'controller') for i in range(12)]
    with ThreadPoolExecutor(max_workers=6) as pool:
        list(pool.map(lambda item: enroll(agent, item, ['audit']), identities))
    assert len(load(agent)['controllers']) == 14


def test_revoke_unknown_fails(lab):
    _, agent, _, _ = lab
    with pytest.raises(RegistryError, match='Unknown controller'):
        revoke(agent, '00000000-0000-4000-8000-000000000000')


def test_restricted_permissions_survive_rotation(lab, tmp_path):
    _, agent, _, agent_doc = lab
    restricted = identity_create(tmp_path / 'restricted', 'controller')
    enroll(agent, restricted, [])
    fresh = identity_create(tmp_path / 'restricted-new', 'controller')
    fresh['id'] = restricted['id']
    (tmp_path / 'restricted-new' / 'identity.json').write_text(json.dumps(fresh))
    rotate(agent, fresh)
    with pytest.raises(RejectedRequest, match='permission denied'):
        process(agent, canonical_json(request_new(tmp_path / 'restricted-new', agent_doc)))
    with pytest.raises(RegistryError, match='permission denied'):
        authorize(agent, restricted['id'], 'audit')
