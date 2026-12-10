"""Contract regressions without running Vagrant or root services."""
from __future__ import annotations

import json
from pathlib import Path
import sys
from unittest.mock import patch

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from p2_socket_bridge import evaluate
from p2_agent_entry import _receipt, Rejected


def test_apply_is_attested_once():
    body = json.dumps({"action": "apply"}).encode()
    expected = {"result": {"action": "apply", "status": "success"},
                "broker_receipt": {"signature": "fake"}}
    with patch("p2_socket_bridge.execute_attested", return_value=expected) as attested:
        with patch("p2_socket_bridge.authorize") as authorize:
            assert evaluate(body, 1001, allowed_uid=1001) == expected
            attested.assert_called_once_with(body)
            authorize.assert_not_called()


def test_other_actions_require_broker_authorization():
    body = json.dumps({"action": "unresolved"}).encode()
    with patch("p2_socket_bridge.authorize", return_value={
            "action": "unresolved", "txid": None, "payload": None,
            "request_id": "request"}) as authorize:
        with patch("p2_socket_bridge.execute", return_value={"action": "unresolved"}):
            result = evaluate(body, 1001, allowed_uid=1001)
    authorize.assert_called_once()
    assert "broker_receipt" not in result


def test_wrong_socket_user_denied():
    with pytest.raises(ValueError):
        evaluate(b'{}', 1002, allowed_uid=1001)


def test_agent_receipt_includes_broker_receipt():
    request = {"request_id": "request", "server_id": "server", "action": "apply"}
    result = {"request_id": "request", "result": {"action": "apply"},
              "broker_receipt": {"signature": "signed-by-broker"}}
    with patch("p2_agent_entry.read_public", return_value={"id": "agent"}):
        with patch("p2_agent_entry.sign", return_value="agent-signature"):
            document = json.loads(_receipt(Path("/not-needed"), request, result))
    assert document["broker_receipt"] == result["broker_receipt"]
    assert document["signature"] == "agent-signature"


def test_unexpected_receipt_rejected():
    request = {"request_id": "request", "server_id": "server", "action": "status"}
    result = {"request_id": "request", "result": {"action": "status"},
              "broker_receipt": {"signature": "unexpected"}}
    with patch("p2_agent_entry.read_public", return_value={"id": "agent"}):
        with pytest.raises(Rejected):
            _receipt(Path("/not-needed"), request, result)
