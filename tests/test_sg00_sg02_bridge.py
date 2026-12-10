"""Isolated M00-SG02 contract tests; no VM or system changes."""
import copy
import json
import sys
from pathlib import Path
from uuid import uuid4

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] /
                       'sg-module00-controller-agent-v0.1'))
from sg00.identity import identity_create, sign
from sg00.sg02_bridge import (
    DOMAIN_RECEIPT, SG02Denied, canonical, classify_change, issue,
    make_request, verify_evidence, verify_chain,
)

HASH_A = 'a' * 64
HASH_B = 'b' * 64
HASH_C = 'c' * 64
HASH_D = 'd' * 64


@pytest.fixture
def identities(tmp_path):
    agent_state = tmp_path / 'agent'
    controller_state = tmp_path / 'controller'
    agent = identity_create(agent_state, 'agent')
    controller = identity_create(controller_state, 'controller')
    (agent_state / 'controller.json').write_text(json.dumps(controller))
    return agent_state, controller_state, agent, controller


def request_for(identities):
    _, controller_state, agent, _ = identities
    return make_request(controller_state, agent['id'], str(uuid4()),
                        HASH_A, HASH_B, HASH_C, HASH_D)


def expected(req):
    return {key: req[key] for key in ('server_id', 'execution_id',
            'manifest_sha256', 'before_sha256', 'after_sha256',
            'comparison_sha256')}


def test_sign_and_independent_verification(identities):
    agent_state, _, agent, _ = identities
    req = request_for(identities)
    bundle = issue(agent_state, req)
    assert verify_evidence(bundle, agent, expected(req))
    assert bundle['record']['sequence'] == 1
    assert bundle['record']['previous_hash'] == '0' * 64


def test_chain(identities):
    agent_state, _, agent, _ = identities
    first = issue(agent_state, request_for(identities))
    req = request_for(identities)
    second = issue(agent_state, req)
    assert second['record']['sequence'] == 2
    assert second['record']['previous_hash'] == first['record_sha256']
    assert verify_evidence(second, agent, expected(req))


def test_replay_is_rejected(identities):
    agent_state = identities[0]
    req = request_for(identities)
    issue(agent_state, req)
    with pytest.raises(SG02Denied, match='Replay'):
        issue(agent_state, req)


def test_invalid_controller_signature(identities):
    req = request_for(identities)
    req['manifest_sha256'] = HASH_D
    with pytest.raises(SG02Denied, match='signature'):
        issue(identities[0], req)


def test_wrong_server(identities):
    req = request_for(identities)
    req['server_id'] = str(uuid4())
    with pytest.raises(SG02Denied):
        issue(identities[0], req)


def test_unknown_controller(identities):
    agent_state, controller_state, agent, _ = identities
    foreign_state = agent_state.parent / 'foreign'
    identity_create(foreign_state, 'controller')
    req = make_request(foreign_state, agent['id'], str(uuid4()),
                       HASH_A, HASH_B, HASH_C, HASH_D)
    with pytest.raises(SG02Denied, match='denied'):
        issue(agent_state, req)


def test_wrong_evidence_type(identities):
    req = request_for(identities)
    req['type'] = 'arbitrary.data'
    with pytest.raises(SG02Denied, match='type'):
        issue(identities[0], req)


def test_evidence_tampering(identities):
    req = request_for(identities)
    bundle = issue(identities[0], req)
    bad = copy.deepcopy(bundle)
    bad['record']['comparison_sha256'] = HASH_A
    assert not verify_evidence(bad, identities[2], expected(req))
    bad = copy.deepcopy(bundle)
    bad['record']['signature'] = 'bad'
    assert not verify_evidence(bad, identities[2], expected(req))
    bad = copy.deepcopy(bundle)
    bad['record_sha256'] = HASH_A
    assert not verify_evidence(bad, identities[2], expected(req))


def test_expected_hash_mismatch(identities):
    req = request_for(identities)
    bundle = issue(identities[0], req)
    exp = expected(req)
    exp['before_sha256'] = HASH_A
    assert not verify_evidence(bundle, identities[2], exp)


def test_invalid_hash(identities):
    with pytest.raises(SG02Denied):
        make_request(identities[1], identities[2]['id'], str(uuid4()),
                     'not-a-hash', HASH_B, HASH_C, HASH_D)


def test_missing_authorization_proof():
    assert classify_change({'verifiable': True}, None, None) == 'observed_unattributed'
    assert classify_change({'verifiable': False}, None, None) == 'indeterminate'


def receipt_fixture(tmp_path):
    state = tmp_path / 'broker'
    broker = identity_create(state, 'agent')
    receipt = {
        'schema': 1, 'issuer': 'sg00.privileged-broker.v1',
        'transaction_id': str(uuid4()), 'authorization_id': str(uuid4()),
        'controller_id': str(uuid4()), 'server_id': str(uuid4()),
        'path': '/etc/example.conf', 'operation': 'modify',
        'before_sha256': HASH_A, 'after_sha256': HASH_B,
        'outcome': 'verified_success',
    }
    receipt['signature'] = sign(DOMAIN_RECEIPT + canonical(receipt), state)
    observed = dict(receipt, verifiable=True)
    return observed, receipt, broker


def test_pinned_broker_receipt(tmp_path):
    observed, receipt, broker = receipt_fixture(tmp_path)
    assert classify_change(observed, receipt, broker) == 'authorized_executed'


def test_wrong_scope(tmp_path):
    observed, receipt, broker = receipt_fixture(tmp_path)
    observed['path'] = '/etc/other.conf'
    assert classify_change(observed, receipt, broker) == 'outside_authorized_scope'


def test_forged_receipt(tmp_path):
    observed, receipt, broker = receipt_fixture(tmp_path)
    receipt['authorization_id'] = str(uuid4())
    assert classify_change(observed, receipt, broker) == 'observed_unattributed'


def test_untrusted_broker(tmp_path):
    observed, receipt, _ = receipt_fixture(tmp_path)
    _, _, other = receipt_fixture(tmp_path / 'other')
    assert classify_change(observed, receipt, other) == 'observed_unattributed'


def test_declared_operations_are_not_proof():
    observed = {'verifiable': True, 'expected_changes': ['/etc/example.conf']}
    assert classify_change(observed, None, None) == 'observed_unattributed'


def test_full_chain_validation(identities):
    agent_state, _, agent, _ = identities
    first_request = request_for(identities)
    second_request = request_for(identities)
    first = issue(agent_state, first_request)
    second = issue(agent_state, second_request)
    assert verify_chain([first, second], agent,
                        [expected(first_request), expected(second_request)])
    assert not verify_chain([second], agent, [expected(second_request)])
    assert not verify_chain([second, first], agent,
                            [expected(second_request), expected(first_request)])
