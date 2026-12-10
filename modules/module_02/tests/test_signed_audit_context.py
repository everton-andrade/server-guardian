"""M00 signature integration tests, with ephemeral identities only."""

from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import UUID

import pytest

from modules.module_02.client_evidence import build_report
from modules.module_02.snapshot import collect_manifest
from modules.module_02.signed_audit_context import verify_audit_context


def signed_material(tmp_path):
    from server_guardian_core.canonical import canonical_json
    from server_guardian_core.models import (
        ExecutionStatus, Operation, RequestEnvelope, ResponseEnvelope,
    )
    from sg00.identity import identity_create, sign
    from sg00.evidence_chain import append, digest
    from sg00.security import PROTOCOL_VERSION

    root = tmp_path / 'target'
    root.mkdir()
    (root / 'file').write_text('x')
    before = collect_manifest(root)
    after = collect_manifest(root)
    evidence = build_report(before, after)
    ctrl_state = tmp_path / 'controller'
    agent_state = tmp_path / 'agent'
    controller = identity_create(ctrl_state, 'controller')
    agent = identity_create(agent_state, 'agent')
    now = datetime.now(timezone.utc)
    req_unsigned = RequestEnvelope(
        protocol_version=PROTOCOL_VERSION,
        request_id=__import__('uuid').uuid4(),
        controller_id=UUID(controller['id']), server_id=UUID(agent['id']),
        operation=Operation.AUDIT, profile='general', parameters={},
        issued_at=now, expires_at=now + timedelta(seconds=90),
        nonce='nonce-test', signature='pending',
    )
    request = req_unsigned.model_copy(update={
        'signature': sign(canonical_json(req_unsigned, omit_signature=True), ctrl_state)
    })
    inventory = {'distribution': 'ubuntu', 'version': '22.04'}
    manifest, mh = append(agent_state, str(request.request_id), agent['id'], inventory)
    res_unsigned = ResponseEnvelope(
        protocol_version=PROTOCOL_VERSION,
        response_id=__import__('uuid').uuid4(),
        request_id=request.request_id, server_id=request.server_id,
        agent_version='0.1.0', started_at=now, completed_at=now,
        status=ExecutionStatus.SUCCESS,
        result={'inventory': inventory, 'evidence_manifest': manifest},
        evidence_manifest_hash=mh, signature='pending',
    )
    response = res_unsigned.model_copy(update={
        'signature': sign(canonical_json(res_unsigned, omit_signature=True), agent_state)
    })
    return (request.model_dump(mode='json'), response.model_dump(mode='json'),
            agent, controller, evidence, before, after)


def test_verified_audit_does_not_sign_sg02(tmp_path):
    output = verify_audit_context(*signed_material(tmp_path))
    assert output['verified_module00_audit'] is True
    assert output['binding_status'] == 'context_only_not_signed'
    assert output['sg02_signature_status'] == 'unsigned'
    assert output['change_authorization_status'] == 'not_verified'


def test_modified_response_rejected(tmp_path):
    args = list(signed_material(tmp_path))
    args[1]['result']['inventory']['version'] = 'forged'
    with pytest.raises(ValueError):
        verify_audit_context(*args)


def test_modified_request_rejected(tmp_path):
    args = list(signed_material(tmp_path))
    args[0]['nonce'] = 'forged'
    with pytest.raises(ValueError):
        verify_audit_context(*args)


def test_modified_snapshot_rejected(tmp_path):
    args = list(signed_material(tmp_path))
    args[-1]['records']['file']['sha256'] = '0' * 64
    with pytest.raises(ValueError):
        verify_audit_context(*args)


def test_wrong_identity_rejected(tmp_path):
    args = list(signed_material(tmp_path))
    args[2]['id'] = '00000000-0000-0000-0000-000000000000'
    with pytest.raises(ValueError):
        verify_audit_context(*args)
