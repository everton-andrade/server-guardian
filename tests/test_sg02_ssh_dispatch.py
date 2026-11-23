"""SG02 SSH protocol gate, backward-compatibility, negative cases."""
import json
import sys
from pathlib import Path
from uuid import uuid4

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'sg-module00-controller-agent-v0.1'))
import p2_agent_entry as entry
from sg00.sg02_bridge import canonical


def specimen():
    return {
        'schema': 1, 'type': 'sg02.evidence-manifest.v1',
        'request_id': str(uuid4()), 'controller_id': str(uuid4()),
        'server_id': str(uuid4()), 'execution_id': str(uuid4()),
        'manifest_sha256': 'a' * 64, 'before_sha256': 'b' * 64,
        'after_sha256': 'c' * 64, 'comparison_sha256': 'd' * 64,
        'issued_at': '2026-11-17T00:00:00Z',
        'expires_at': '2026-11-17T00:01:30Z',
        'nonce': 'a' * 48, 'signature': 'dummy',
    }


def test_route_sg02_without_broker(monkeypatch, tmp_path):
    request = specimen()
    called = []
    monkeypatch.setattr(entry, 'issue_sg02', lambda state, value:
                        called.append((state, value)) or {'safe': True})
    monkeypatch.setattr(entry, 'exchange', lambda *_: pytest.fail('Broker called'))
    assert json.loads(entry.dispatch(tmp_path, canonical(request))) == {'safe': True}
    assert called == [(tmp_path, request)]


def test_audit_still_passes_existing_processor(monkeypatch, tmp_path):
    monkeypatch.setattr(entry, 'process', lambda state, data: b'audit-ok')
    assert entry.dispatch(tmp_path, b'{"protocol_version":"1.0"}') == b'audit-ok'


def test_unknown_signed_type_rejected():
    request = specimen()
    request['type'] = 'arbitrary.sign'
    with pytest.raises(entry.Rejected):
        entry.classify(canonical(request))


def test_mixed_protocol_rejected():
    request = specimen()
    request['protocol_version'] = '1.0'
    with pytest.raises(entry.Rejected):
        entry.classify(canonical(request))


def test_duplicate_json_key_rejected():
    body = canonical(specimen()).replace(b'"schema":1', b'"schema":1,"schema":1')
    with pytest.raises(entry.Rejected):
        entry.classify(body)


def test_missing_signed_field_rejected():
    request = specimen()
    del request['signature']
    with pytest.raises(entry.Rejected):
        entry.classify(canonical(request))


def test_p2_fixture_protocol_preserved():
    request = {
        'schema': 1, 'request_id': str(uuid4()),
        'controller_id': str(uuid4()), 'server_id': str(uuid4()),
        'action': 'unresolved', 'payload': None, 'txid': None,
        'issued_at': 'test', 'expires_at': 'test',
        'nonce': 'test', 'signature': 'test',
    }
    assert entry.classify(canonical(request))[0] == 'p2'
