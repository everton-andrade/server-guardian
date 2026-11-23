"""Stage 6 registry migration and least privilege regression tests."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from server_guardian_core.canonical import canonical_json
from sg00.controllers import RegistryError, authorize, enroll, load
from sg00.identity import identity_create
from sg00.security import RejectedRequest, process, request_new, verify_response


@pytest.fixture
def lab(tmp_path: Path) -> tuple[Path, Path, dict[str, str]]:
    old = tmp_path / 'old'
    agent = tmp_path / 'agent'
    old_doc = identity_create(old, 'controller')
    agent_doc = identity_create(agent, 'agent')
    (agent / 'controller.json').write_text(json.dumps(old_doc))
    return old, agent, agent_doc


def test_legacy_controller_works(lab):
    old, agent, agent_doc = lab
    req = request_new(old, agent_doc)
    verify_response(process(agent, canonical_json(req)), req, agent_doc)
    assert not (agent / 'controllers.json').exists()


def test_second_controller_and_individual_rights(lab, tmp_path):
    old, agent, agent_doc = lab
    second = tmp_path / 'second'
    denied = tmp_path / 'denied'
    second_doc = identity_create(second, 'controller')
    denied_doc = identity_create(denied, 'controller')
    enroll(agent, second_doc, ['audit'])
    enroll(agent, denied_doc, [])
    for state in (old, second):
        request = request_new(state, agent_doc)
        verify_response(process(agent, canonical_json(request)), request, agent_doc)
    with pytest.raises(RejectedRequest, match='permission denied'):
        process(agent, canonical_json(request_new(denied, agent_doc)))
    assert (agent / 'controllers.json').stat().st_mode & 0o077 == 0
    assert len(load(agent)['controllers']) == 3


def test_existing_identity_conflict_rejected(lab, tmp_path):
    _, agent, _ = lab
    identity = identity_create(tmp_path / 'other', 'controller')
    enroll(agent, identity, ['audit'])
    enroll(agent, identity, ['audit'])
    with pytest.raises(RegistryError, match='cannot be overwritten'):
        enroll(agent, identity, [])


def test_unknown_denied_after_registry(lab, tmp_path):
    _, agent, agent_doc = lab
    identity = identity_create(tmp_path / 'second', 'controller')
    enroll(agent, identity, [])
    unknown = tmp_path / 'unknown'
    identity_create(unknown, 'controller')
    with pytest.raises(RejectedRequest, match='Unknown controller'):
        process(agent, canonical_json(request_new(unknown, agent_doc)))


def test_corrupt_registry_fails_closed(lab, tmp_path):
    old, agent, agent_doc = lab
    identity = identity_create(tmp_path / 'second', 'controller')
    enroll(agent, identity, ['audit'])
    (agent / 'controllers.json').write_text('{broken')
    with pytest.raises(RejectedRequest, match='Invalid Controller registry'):
        process(agent, canonical_json(request_new(old, agent_doc)))


def test_symlink_registry_fails_closed(lab, tmp_path):
    old, agent, agent_doc = lab
    target = tmp_path / 'other.json'
    target.write_text('{}')
    (agent / 'controllers.json').symlink_to(target)
    with pytest.raises(RejectedRequest):
        process(agent, canonical_json(request_new(old, agent_doc)))


def test_old_identity_cannot_gain_permissions(lab):
    old, agent, _ = lab
    entry = load(agent)['controllers'][json.loads((old / 'identity.json').read_text())['id']]
    assert entry['permissions'] == ['audit']
    with pytest.raises(RegistryError, match='permission denied'):
        authorize(agent, entry['identity']['id'], 'apply')
