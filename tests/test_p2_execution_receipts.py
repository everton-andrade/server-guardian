"""Contract and negative tests for root-broker execution receipts."""
from __future__ import annotations

import base64
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from uuid import uuid4

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from p2_execution_receipts import (ReceiptDenied, attest_success, execute_attested,
                                   initialize_key, public_identity, verify_receipt)
from p2_privileged_broker import execute
from p2_signed_policy import canonical


@pytest.fixture
def lab(tmp_path: Path):
    root = tmp_path / "broker"
    root.mkdir(mode=0o700)
    key = Ed25519PrivateKey.generate()
    public = key.public_key().public_bytes(serialization.Encoding.Raw,
                                           serialization.PublicFormat.Raw)
    controller_id, server_id = str(uuid4()), str(uuid4())
    policy = {"controller_id": controller_id, "server_id": server_id,
              "controller_public_key": base64.b64encode(public).decode()}
    (root / "p2-policy.json").write_text(json.dumps(policy), encoding="utf-8")
    initialize_key(root, require_root=False)
    execute("initialize", root=root, require_root=False)
    tx = execute("prepare", payload="lab_alpha", root=root,
                 require_root=False)["txid"]
    now = datetime.now(timezone.utc)
    request = {"schema": 1, "request_id": str(uuid4()),
               "controller_id": controller_id, "server_id": server_id,
               "action": "apply", "payload": "lab_alpha", "txid": tx,
               "nonce": "a" * 48,
               "issued_at": now.isoformat().replace("+00:00", "Z"),
               "expires_at": (now + timedelta(seconds=60)).isoformat().replace("+00:00", "Z")}
    request["signature"] = base64.b64encode(key.sign(canonical(request))).decode()
    return root, request


def _expected(receipt):
    return {k: v for k, v in receipt.items() if k not in
            {"schema", "issuer", "outcome", "signature"}}


def test_authorized_execution_produces_verifiable_receipt(lab):
    root, request = lab
    answer = execute_attested(canonical(request), root=root, require_root=False)
    receipt = answer["broker_receipt"]
    assert answer["result"]["status"] == "success"
    assert verify_receipt(receipt, public_identity(root, require_root=False),
                          _expected(receipt))
    assert receipt["authorization_id"] == request["request_id"]


def test_replay_rejected(lab):
    root, request = lab
    execute_attested(canonical(request), root=root, require_root=False)
    with pytest.raises(ValueError):
        execute_attested(canonical(request), root=root, require_root=False)


def test_tampered_controller_signature(lab):
    root, request = lab
    request["payload"] = "lab_beta"
    with pytest.raises(ValueError):
        execute_attested(canonical(request), root=root, require_root=False)


def test_uncommitted_transaction_not_attested(lab):
    root, request = lab
    result = {"action": "apply", "txid": request["txid"], "status": "success"}
    with pytest.raises(ReceiptDenied):
        attest_success(root, request, result, require_root=False)


def test_wrong_payload_in_authorization_rejected(lab):
    root, request = lab
    execute("apply", txid=request["txid"], payload="lab_alpha", root=root,
            require_root=False)
    request["payload"] = "lab_beta"
    with pytest.raises(ReceiptDenied):
        attest_success(root, request, {"action": "apply", "txid": request["txid"],
                                       "status": "success"}, require_root=False)


def test_modified_fixture_blocks_attestation(lab):
    root, request = lab
    execute("apply", txid=request["txid"], payload="lab_alpha", root=root,
            require_root=False)
    (root / "fixtures/control.txt").write_text("unauthorized", encoding="utf-8")
    with pytest.raises(ReceiptDenied):
        attest_success(root, request, {"action": "apply", "txid": request["txid"],
                                       "status": "success"}, require_root=False)


def test_tampered_receipt_rejected(lab):
    root, request = lab
    receipt = execute_attested(canonical(request), root=root,
                               require_root=False)["broker_receipt"]
    expected = _expected(receipt)
    receipt["after_sha256"] = "0" * 64
    assert not verify_receipt(receipt, public_identity(root, require_root=False), expected)


def test_unpinned_public_rejected(lab):
    root, request = lab
    receipt = execute_attested(canonical(request), root=root,
                               require_root=False)["broker_receipt"]
    bogus_root = root.parent / "other"
    bogus_root.mkdir()
    initialize_key(bogus_root, require_root=False)
    assert not verify_receipt(receipt, public_identity(bogus_root, require_root=False),
                              _expected(receipt))


def test_scope_mismatch_rejected(lab):
    root, request = lab
    receipt = execute_attested(canonical(request), root=root,
                               require_root=False)["broker_receipt"]
    expected = _expected(receipt)
    expected["path"] = "/etc/ssh/sshd_config"
    assert not verify_receipt(receipt, public_identity(root, require_root=False), expected)


def test_key_not_overwritten(lab):
    root, _ = lab
    previous = public_identity(root, require_root=False)
    with pytest.raises(FileExistsError):
        initialize_key(root, require_root=False)
    assert previous == public_identity(root, require_root=False)


def test_non_apply_denied(lab):
    root, request = lab
    request["action"] = "status"
    request["payload"] = None
    # Invalid signature: request must not be reinterpreted as an authorization.
    with pytest.raises(ValueError):
        execute_attested(canonical(request), root=root, require_root=False)


def test_sg02_existing_classifier_accepts_pinned_receipt(lab):
    from sg00.sg02_bridge import classify_change
    root, request = lab
    receipt = execute_attested(canonical(request), root=root,
                               require_root=False)["broker_receipt"]
    observed = {**_expected(receipt), "verifiable": True}
    assert classify_change(observed, receipt, public_identity(root, require_root=False)) == "authorized_executed"
    assert classify_change(observed, None, None) == "observed_unattributed"
    assert classify_change({**observed, "path": "/etc/passwd"}, receipt,
                           public_identity(root, require_root=False)) == "outside_authorized_scope"
