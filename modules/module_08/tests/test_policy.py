"""Commercial policy regression tests, isolated from host and module 00."""

from __future__ import annotations

import base64
import json
from datetime import datetime, timedelta, timezone
from typing import Any

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from modules.module_08.contracts.canonical import parse_document, signing_bytes
from modules.module_08.crypto.verifier import LicenseStatus
from modules.module_08.validation import PolicyStatus, evaluate_license_policy


def _license(*, features: list[str] | None = None, max_servers: int = 2) -> tuple[bytes, dict[str, bytes]]:
    private_key = Ed25519PrivateKey.generate()
    public_key = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    payload: dict[str, Any] = {
        "license_id": "policy-license-0001",
        "product": "server-guardian",
        "edition": "professional",
        "issued_at": "2026-01-01T00:00:00Z",
        "not_before": "2026-01-01T00:00:00Z",
        "expires_at": "2027-01-01T00:00:00Z",
        "max_servers": max_servers,
        "features": features if features is not None else ["audit", "hardening", "inventory"],
        "issuer_key_id": "policy-test-key",
    }
    envelope = {"schema_version": 1, "payload": payload, "signature": "A" * 86}
    raw = json.dumps(envelope).encode("ascii")
    signature = private_key.sign(signing_bytes(parse_document(raw)))
    envelope["signature"] = base64.urlsafe_b64encode(signature).rstrip(b"=").decode("ascii")
    return json.dumps(envelope).encode("ascii"), {"policy-test-key": public_key}


def _evaluate(
    *,
    operation: str = "hardening",
    server_id: str = "server-a",
    registered: list[str] | None = None,
    now: datetime | None = None,
    features: list[str] | None = None,
    max_servers: int = 2,
) -> PolicyStatus:
    document, keys = _license(features=features, max_servers=max_servers)
    result = evaluate_license_policy(
        document, keys, operation=operation, server_id=server_id,
        registered_server_ids=[] if registered is None else registered,
        now=now or datetime(2026, 6, 1, tzinfo=timezone.utc),
    )
    assert not result.operation_permitted
    return result.status


def test_valid_license_still_needs_activation() -> None:
    assert _evaluate() is PolicyStatus.PENDING_ACTIVATION


def test_now_at_not_before_is_eligible() -> None:
    now = datetime(2026, 1, 1, tzinfo=timezone.utc)
    assert _evaluate(now=now) is PolicyStatus.PENDING_ACTIVATION


def test_before_start() -> None:
    now = datetime(2025, 12, 31, 23, 59, 59, tzinfo=timezone.utc)
    assert _evaluate(now=now) is PolicyStatus.NOT_YET_VALID


def test_expires_at_exclusive() -> None:
    now = datetime(2027, 1, 1, tzinfo=timezone.utc)
    assert _evaluate(now=now) is PolicyStatus.EXPIRED


def test_timezone_offset_correctly_converted() -> None:
    tz = timezone(timedelta(hours=-3))
    now = datetime(2026, 12, 31, 21, 0, tzinfo=tz)
    assert _evaluate(now=now) is PolicyStatus.EXPIRED


def test_missing_feature() -> None:
    assert _evaluate(operation="hardening", features=["audit", "inventory"]) is PolicyStatus.FEATURE_NOT_LICENSED


def test_unknown_operation_is_invalid_request() -> None:
    assert _evaluate(operation="ssh") is PolicyStatus.INVALID_REQUEST


def test_server_capacity_counts_new_server() -> None:
    assert _evaluate(registered=["server-b", "server-c"]) is PolicyStatus.SERVER_LIMIT_EXCEEDED


def test_existing_server_does_not_consume_new_slot() -> None:
    assert _evaluate(registered=["server-a", "server-b"]) is PolicyStatus.PENDING_ACTIVATION


def test_exact_limit_is_allowed() -> None:
    assert _evaluate(registered=["server-b"]) is PolicyStatus.PENDING_ACTIVATION


def test_duplicate_identity_rejected() -> None:
    assert _evaluate(registered=["server-b", "server-b"]) is PolicyStatus.INVALID_REQUEST


def test_invalid_server_identity_rejected() -> None:
    assert _evaluate(server_id="\n") is PolicyStatus.INVALID_REQUEST


def test_naive_datetime_rejected() -> None:
    assert _evaluate(now=datetime(2026, 6, 1)) is PolicyStatus.INVALID_REQUEST


def test_untrusted_license_is_rejected_without_entitlement() -> None:
    document, _ = _license()
    result = evaluate_license_policy(
        document, {}, operation="hardening", server_id="server-a",
        registered_server_ids=[],
    )
    assert result.status is PolicyStatus.INVALID_LICENSE
    assert result.verification_status is LicenseStatus.UNKNOWN_ISSUER
    assert not result.authenticated
    assert not result.operation_permitted


def test_tampered_license_not_considered_valid() -> None:
    document, keys = _license()
    changed = document.replace(b'"max_servers": 2', b'"max_servers": 3')
    assert changed != document
    result = evaluate_license_policy(
        changed, keys, operation="hardening", server_id="server-a",
        registered_server_ids=[],
    )
    assert result.status is PolicyStatus.INVALID_LICENSE
    assert not result.operation_permitted


def test_read_only_registry() -> None:
    document, keys = _license()
    registered = ["server-b"]
    result = evaluate_license_policy(
        document, keys, operation="hardening", server_id="server-a",
        registered_server_ids=registered, now=datetime(2026, 6, 1, tzinfo=timezone.utc),
    )
    assert result.registered_servers == 2
    assert registered == ["server-b"]


@pytest.mark.parametrize("value", ["", "\x00", "ü", "x" * 129])
def test_malformed_server_ids(value: str) -> None:
    assert _evaluate(server_id=value) is PolicyStatus.INVALID_REQUEST
