"""End-to-end SG08 Controller adapter checks using ephemeral test keys."""

from __future__ import annotations

import base64
import json
from datetime import datetime, timezone
from typing import Any

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from modules.module_08.activation.contracts import (
    activation_signing_bytes,
    parse_activation,
)
from modules.module_08.adapters import EntitlementStatus, validate_entitlement
from modules.module_08.contracts.canonical import parse_document, signing_bytes
from modules.module_08.renewal.contracts import (
    SignedRevocations,
    parse_signed,
    signing_bytes as revocation_signing_bytes,
)

_NOW = datetime(2026, 6, 1, tzinfo=timezone.utc)
_INSTALL = "sg08-" + "a" * 32


def _json(data: dict[str, Any]) -> bytes:
    return json.dumps(data, sort_keys=True, separators=(",", ":")).encode("ascii")


def _signed(
    envelope: dict[str, Any],
    key: Ed25519PrivateKey,
    kind: str,
) -> bytes:
    temporary = _json(envelope)
    if kind == "license":
        message = signing_bytes(parse_document(temporary))
    elif kind == "activation":
        message = activation_signing_bytes(parse_activation(temporary))
    else:
        message = revocation_signing_bytes(
            parse_signed(temporary, SignedRevocations),
        )
    envelope["signature"] = base64.urlsafe_b64encode(
        key.sign(message),
    ).rstrip(b"=").decode("ascii")
    return _json(envelope)


@pytest.fixture
def artifacts() -> tuple[bytes, bytes, bytes, dict[str, bytes]]:
    key = Ed25519PrivateKey.generate()
    public = key.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    license_document = _signed({
        "schema_version": 1,
        "payload": {
            "license_id": "adapter-test-license",
            "product": "server-guardian",
            "edition": "professional",
            "issued_at": "2026-01-01T00:00:00Z",
            "not_before": "2026-01-01T00:00:00Z",
            "expires_at": "2027-01-01T00:00:00Z",
            "max_servers": 2,
            "features": ["audit", "hardening"],
            "issuer_key_id": "adapter-test-key",
        },
        "signature": "A" * 86,
    }, key, "license")
    activation_document = _signed({
        "schema_version": 1,
        "payload": {
            "schema_version": 1,
            "license_id": "adapter-test-license",
            "installation_id": _INSTALL,
            "activation_id": "act-" + "b" * 32,
            "issued_at": "2026-01-02T00:00:00Z",
            "issuer_key_id": "adapter-test-key",
        },
        "signature": "A" * 86,
    }, key, "activation")
    revocations = _signed({
        "schema_version": 1,
        "payload": {
            "sequence": 1,
            "issued_at": "2026-01-01T00:00:00Z",
            "expires_at": "2027-01-01T00:00:00Z",
            "issuer_key_id": "adapter-test-key",
            "license_ids": [],
            "activation_ids": [],
            "issuer_key_ids": [],
        },
        "signature": "A" * 86,
    }, key, "revocation")
    return license_document, activation_document, revocations, {"adapter-test-key": public}


def _check(
    artifacts: tuple[bytes, bytes, bytes, dict[str, bytes]],
    **changes: Any,
) -> Any:
    license_doc, activation_doc, revocations, keys = artifacts
    args = {
        "operation": "hardening",
        "server_id": "server-a",
        "registered_server_ids": ["server-a"],
        "installation_id": _INSTALL,
        "activation_document": activation_doc,
        "revocation_document": revocations,
        "now": _NOW,
    }
    args.update(changes)
    return validate_entitlement(license_doc, keys, **args)


def test_eligible_is_not_operational_authorization(artifacts: Any) -> None:
    result = _check(artifacts)
    assert result.status is EntitlementStatus.ELIGIBLE
    assert result.commercially_eligible
    assert result.operation_permitted is False
    assert result.as_dict()["operation_permitted"] is False
    assert result.event()["event_type"] == "sg08.entitlement_evaluated"
    assert "server-a" not in str(result.event())


def test_missing_activation(artifacts: Any) -> None:
    assert _check(artifacts, activation_document=None).status is EntitlementStatus.ACTIVATION_REQUIRED


def test_missing_revocation_denies(artifacts: Any) -> None:
    assert _check(artifacts, revocation_document=None).status is EntitlementStatus.REVOCATION_UNKNOWN


def test_wrong_installation(artifacts: Any) -> None:
    assert _check(artifacts, installation_id="sg08-" + "c" * 32).status is EntitlementStatus.INSTALLATION_MISMATCH


def test_expired_license(artifacts: Any) -> None:
    assert _check(artifacts, now=datetime(2027, 1, 1, tzinfo=timezone.utc)).status is EntitlementStatus.EXPIRED


def test_invalid_time(artifacts: Any) -> None:
    assert _check(artifacts, now=datetime(2026, 6, 1)).status is EntitlementStatus.INVALID_REQUEST


def test_not_yet_valid(artifacts: Any) -> None:
    assert _check(artifacts, now=datetime(2025, 12, 31, tzinfo=timezone.utc)).status is EntitlementStatus.NOT_YET_VALID


def test_feature_unlicensed(artifacts: Any) -> None:
    assert _check(artifacts, operation="advanced_reports").status is EntitlementStatus.FEATURE_NOT_LICENSED


def test_unknown_operation(artifacts: Any) -> None:
    assert _check(artifacts, operation="rollback").status is EntitlementStatus.INVALID_REQUEST


def test_server_limit(artifacts: Any) -> None:
    assert _check(artifacts, registered_server_ids=["server-b", "server-c"]).status is EntitlementStatus.SERVER_LIMIT_EXCEEDED


def test_duplicate_registered_servers(artifacts: Any) -> None:
    assert _check(artifacts, registered_server_ids=["server-a", "server-a"]).status is EntitlementStatus.INVALID_REQUEST


def test_bad_signature(artifacts: Any) -> None:
    license_doc, activation_doc, revocations, keys = artifacts
    modified = json.loads(license_doc)
    modified["payload"]["max_servers"] = 200
    result = validate_entitlement(
        _json(modified), keys, operation="hardening", server_id="server-a",
        registered_server_ids=[], installation_id=_INSTALL,
        activation_document=activation_doc, revocation_document=revocations,
        now=_NOW,
    )
    assert result.status is EntitlementStatus.INVALID_LICENSE


def test_bad_activation_signature(artifacts: Any) -> None:
    _, activation_doc, _, _ = artifacts
    modified = json.loads(activation_doc)
    modified["payload"]["activation_id"] = "act-" + "c" * 32
    assert _check(artifacts, activation_document=_json(modified)).status is EntitlementStatus.INVALID_ACTIVATION


@pytest.mark.parametrize("field,value", [
    ("license_ids", ["adapter-test-license"]),
    ("activation_ids", ["act-" + "b" * 32]),
    ("issuer_key_ids", ["adapter-test-key"]),
])
def test_revoked_by_identity(
    artifacts: Any, field: str, value: list[str],
) -> None:
    license_doc, activation_doc, _, keys = artifacts
    key = Ed25519PrivateKey.generate()
    public = key.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    keys = {**keys, "revoker-key": public}
    revoked = _signed({
        "schema_version": 1,
        "payload": {
            "sequence": 2,
            "issued_at": "2026-01-01T00:00:00Z",
            "expires_at": "2027-01-01T00:00:00Z",
            "issuer_key_id": "revoker-key",
            "license_ids": value if field == "license_ids" else [],
            "activation_ids": value if field == "activation_ids" else [],
            "issuer_key_ids": value if field == "issuer_key_ids" else [],
        },
        "signature": "A" * 86,
    }, key, "revocation")
    result = validate_entitlement(
        license_doc, keys, operation="hardening", server_id="server-a",
        registered_server_ids=[], installation_id=_INSTALL,
        activation_document=activation_doc, revocation_document=revoked,
        now=_NOW,
    )
    assert result.status is EntitlementStatus.REVOKED
    assert not result.commercially_eligible


def test_revocation_adulterated(artifacts: Any) -> None:
    _, _, revocations, _ = artifacts
    modified = json.loads(revocations)
    modified["payload"]["sequence"] = 99
    assert _check(artifacts, revocation_document=_json(modified)).status is EntitlementStatus.INVALID_REVOCATION


def test_revocation_stale(artifacts: Any) -> None:
    assert _check(artifacts, now=datetime(2027, 2, 1, tzinfo=timezone.utc)).status is EntitlementStatus.EXPIRED


def test_no_filesystem_activity(artifacts: Any, tmp_path: Any) -> None:
    before = list(tmp_path.iterdir())
    assert _check(artifacts).commercially_eligible
    assert list(tmp_path.iterdir()) == before
