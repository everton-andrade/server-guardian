"""Security regressions for the restricted P2 SSH dispatch."""
from __future__ import annotations

import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from p2_agent_entry import Rejected, classify, dispatch, _receipt


def _p2() -> dict:
    return dict.fromkeys([
        'schema', 'request_id', 'controller_id', 'server_id', 'action',
        'payload', 'txid', 'issued_at', 'expires_at', 'nonce', 'signature',
    ]) | {'schema': 1, 'action': 'unresolved'}


def test_audit_only_classifies_without_schema():
    assert classify(b'{"protocol_version":"1.0"}')[0] == 'audit'


def test_signed_p2_classifies_with_exact_fields():
    assert classify(json.dumps(_p2()).encode())[0] == 'p2'


@pytest.mark.parametrize('body', [
    b'', b'[]', b'{"schema":1}', b'{"schema":1,"protocol_version":"1.0"}',
    b'{"schema":1,"schema":1}', b'{"operation":"apply"}',
    b'{"protocol_version": "1.0", "protocol_version":"1.0"}',
    b'{' + b'x' * 65540 + b'}',
])
def test_reject_malformed_protocols(body):
    with pytest.raises(Rejected):
        classify(body)


def test_forward_denied_is_not_signed(monkeypatch, tmp_path):
    monkeypatch.setattr('p2_agent_entry.exchange', lambda body: {'status': 'rejected'})
    with pytest.raises(Rejected):
        dispatch(tmp_path, json.dumps(_p2()).encode())


def test_forward_receipt_requires_matching_request_id(monkeypatch, tmp_path):
    monkeypatch.setattr('p2_agent_entry.exchange', lambda body: {
        'request_id': 'not-the-request', 'result': {'action': 'unresolved'},
    })
    with pytest.raises((Rejected, KeyError)):
        dispatch(tmp_path, json.dumps(_p2()).encode())


def test_receipt_requires_matching_broker_action(monkeypatch, tmp_path):
    monkeypatch.setattr('p2_agent_entry.read_public', lambda *args: {'id': 'server-1'})
    with pytest.raises(Rejected):
        _receipt(tmp_path, {'request_id': 'r', 'server_id': 'broker-server',
                            'action': 'apply'},
                 {'request_id': 'r', 'result': {'action': 'prepare'}})


def test_receipt_signed(monkeypatch, tmp_path):
    monkeypatch.setattr('p2_agent_entry.read_public', lambda *args: {'id': 'server-1'})
    monkeypatch.setattr('p2_agent_entry.sign', lambda payload, state: 'test-signature')
    response = json.loads(_receipt(tmp_path, {
        'request_id': 'r', 'server_id': 'broker-server', 'action': 'unresolved'
    }, {'request_id': 'r', 'result': {'action': 'unresolved', 'unresolved': []}}))
    assert response['signature'] == 'test-signature'
    assert response['broker_server_id'] == 'broker-server'
    assert response['server_id'] == 'server-1'
    assert response['result']['unresolved'] == []
