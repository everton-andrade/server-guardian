"""P3D route tests: no privileged operations or system changes."""
from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

import pytest
from p2_signed_policy import Denied
from sg00_lynis_runtime import evaluate_lynis
from sg00_lynis_signed_policy import PURPOSE


def request(operation: str = 'audit.lynis.inspect') -> dict[str, object]:
    return {
        'schema': 1, 'purpose': PURPOSE, 'request_id': 'request',
        'controller_id': 'controller', 'server_id': 'server',
        'execution_id': 'execution', 'operation': operation,
        'approved_install': operation == 'package.install.lynis',
        'issued_at': 'timestamp', 'expires_at': 'timestamp',
        'nonce': 'nonce', 'signature': 'signature',
    }


def test_inspect_only_after_authorization():
    with patch('sg00_lynis_runtime.authorize', return_value=request()) as auth:
        with patch('sg00_lynis_runtime.inspect_lynis'):
            result = evaluate_lynis(b'signed', require_root=False,
                                    inspect_fn=lambda: {'installed': False})
    auth.assert_called_once()
    assert result['operation'] == 'audit.lynis.inspect'
    assert result['result'] == {'installed': False}
    assert result['broker_receipt_verified'] is False
    assert result['artifact_transport_verified'] is False


def test_run_uses_authorized_execution_identifier():
    authorized = request('audit.lynis.run')
    with (
        patch('sg00_lynis_runtime.authorize', return_value=authorized),
        patch('sg00_lynis_runtime.enqueue_operation', return_value={'status': 'failed'}) as queue,
        patch('sg00_lynis_runtime.sign_broker_result', return_value={'signature': 'test'}),
    ):
        result = evaluate_lynis(b'signed')
    queue.assert_called_once_with(authorized, root=Path('/var/lib/server-guardian/p2-broker-lab'))
    assert result['execution_id'] == 'execution'
    assert result['result']['status'] == 'failed'


def test_install_stays_denied_even_with_signed_consent():
    with patch('sg00_lynis_runtime.authorize', return_value=request('package.install.lynis')):
        with patch('sg00_lynis_runtime.enqueue_operation') as queue:
            with pytest.raises(Denied, match='Privileged executor unavailable'):
                evaluate_lynis(b'signed', require_root=False)
        queue.assert_not_called()


def test_no_execution_when_authorization_fails():
    with patch('sg00_lynis_runtime.authorize', side_effect=Denied('replay')):
        with pytest.raises(Denied, match='replay'):
            evaluate_lynis(b'replayed', require_root=False,
                           inspect_fn=lambda: pytest.fail('executed'))


def test_unknown_operation_rejected():
    with patch('sg00_lynis_runtime.authorize', return_value=request('shell')):
        with pytest.raises(Denied):
            evaluate_lynis(b'signed', require_root=False)


def test_custom_privileged_root_denied():
    with pytest.raises(Denied):
        evaluate_lynis(b'data', root=Path('/tmp/malicious'))


def test_non_mapping_backend_result_denied():
    with patch('sg00_lynis_runtime.authorize', return_value=request()):
        with pytest.raises(Denied):
            evaluate_lynis(b'signed', require_root=False,
                           inspect_fn=lambda: None)


def test_socket_route_uses_existing_signed_gateway():
    from p2_socket_bridge import evaluate
    body = json.dumps(request()).encode()
    with patch('p2_socket_bridge.evaluate_lynis', return_value={'status': 'ok'}) as gateway:
        assert evaluate(body, 1001, allowed_uid=1001) == {'status': 'ok'}
    gateway.assert_called_once_with(body)


def test_socket_wrong_uid_denied():
    from p2_socket_bridge import evaluate
    with pytest.raises(Denied):
        evaluate(json.dumps(request()).encode(), 1002, allowed_uid=1001)


def test_existing_p2_apply_path_unchanged():
    from p2_socket_bridge import evaluate
    body = json.dumps({'action': 'apply'}).encode()
    with patch('p2_socket_bridge.execute_attested', return_value={'old': True}):
        assert evaluate(body, 1001, allowed_uid=1001) == {'old': True}


def test_p2_unsigned_nonapply_still_authorized():
    from p2_socket_bridge import evaluate
    body = json.dumps({'action': 'status'}).encode()
    with patch('p2_socket_bridge.authorize', return_value={
            'action': 'status', 'txid': 'tx', 'payload': None, 'request_id': 'req'}):
        with patch('p2_socket_bridge.execute', return_value={'status': 'old'}):
            result = evaluate(body, 1001, allowed_uid=1001)
    assert result['result']['status'] == 'old'


def test_agent_classifies_lynis_without_conflating_sg02():
    from p2_agent_entry import classify
    kind, parsed = classify(json.dumps(request()).encode())
    assert kind == 'lynis' and parsed['purpose'] == PURPOSE


def test_agent_rejects_unexpected_broker_identity():
    from p2_agent_entry import _lynis_receipt, Rejected
    req = request()
    response = {
        'schema': 'sg00.lynis-broker-result.v1', 'request_id': 'wrong',
        'controller_id': 'controller', 'server_id': 'server',
        'execution_id': 'execution', 'operation': 'audit.lynis.inspect',
        'result': {'installed': True},
    }
    with pytest.raises(Rejected):
        _lynis_receipt(Path('/unused'), req, response)


def test_agent_receipt_has_explicit_unverified_flags():
    from p2_agent_entry import _lynis_receipt
    req = request()
    response = {
        'schema': 'sg00.lynis-broker-result.v1', 'request_id': 'request',
        'controller_id': 'controller', 'server_id': 'server',
        'execution_id': 'execution', 'operation': 'audit.lynis.inspect',
        'result': {'installed': True}, 'broker_receipt_verified': False,
        'artifact_transport_verified': False,
    }
    with patch('p2_agent_entry.read_public', return_value={'id': 'server'}):
        with patch('p2_agent_entry.sign', return_value='signature'):
            signed = json.loads(_lynis_receipt(Path('/unused'), req, response))
    assert signed['broker_result']['broker_receipt_verified'] is False
    assert signed['signature'] == 'signature'


def test_agent_receipt_binds_broker_and_agent_separately():
    from p2_agent_entry import _lynis_receipt
    req = request()
    response = {
        'schema': 'sg00.lynis-broker-result.v1', 'request_id': 'request',
        'controller_id': 'controller', 'server_id': 'server',
        'execution_id': 'execution', 'operation': 'audit.lynis.inspect',
        'result': {'installed': False},
    }
    with patch('p2_agent_entry.read_public', return_value={'id': 'agent-id'}):
        with patch('p2_agent_entry.sign', return_value='signed'):
            payload = json.loads(_lynis_receipt(Path('/unused'), req, response))
    assert payload['server_id'] == 'agent-id'
    assert payload['broker_server_id'] == 'server'
