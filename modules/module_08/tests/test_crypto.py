"""Isolated signing fixtures and adversarial SG08 verifier tests."""

from __future__ import annotations

import base64
import json
from typing import Any

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from modules.module_08 import LicenseStatus, verify_license
from modules.module_08.contracts.canonical import parse_document, signing_bytes


def _payload() -> dict[str, Any]:
    return {
        "license_id": "license-test-0001",
        "product": "server-guardian",
        "edition": "professional",
        "issued_at": "2026-11-16T00:00:00Z",
        "not_before": "2026-11-16T00:00:00Z",
        "expires_at": "2027-11-16T00:00:00Z",
        "max_servers": 5,
        "features": ["audit", "hardening", "inventory"],
        "issuer_key_id": "test-issuer",
    }


def _encode(value: dict[str, Any]) -> bytes:
    return json.dumps(value, separators=(",", ":")).encode("utf-8")


def _signed() -> tuple[dict[str, Any], bytes]:
    private_key = Ed25519PrivateKey.generate()
    public = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    envelope = {"schema_version": 1, "payload": _payload(), "signature": "A" * 86}
    signature = private_key.sign(signing_bytes(parse_document(_encode(envelope))))
    envelope["signature"] = base64.urlsafe_b64encode(signature).decode("ascii").rstrip("=")
    return envelope, public


def test_valid_license_and_deterministic_canonicalization() -> None:
    envelope, public = _signed()
    original = _encode(envelope)
    alternate = json.dumps(envelope, indent=2, sort_keys=True).encode("utf-8")
    assert signing_bytes(parse_document(original)) == signing_bytes(parse_document(alternate))
    result = verify_license(alternate, {"test-issuer": public})
    assert result.authenticated
    assert result.license is not None
    assert result.license.payload.max_servers == 5


@pytest.mark.parametrize(
    ("field", "replacement"),
    [
        ("expires_at", "2028-11-16T00:00:00Z"),
        ("max_servers", 500),
        ("edition", "community"),
        ("features", ["audit", "hardening", "inventory", "ssh"]),
        ("license_id", "license-test-9999"),
        ("product", "other-product"),
    ],
)
def test_payload_tampering_rejected(field: str, replacement: Any) -> None:
    envelope, public = _signed()
    envelope["payload"][field] = replacement
    assert not verify_license(_encode(envelope), {"test-issuer": public}).authenticated


def test_signature_tampering_rejected() -> None:
    envelope, public = _signed()
    signature = envelope["signature"]
    envelope["signature"] = ("A" if signature[0] != "A" else "B") + signature[1:]
    assert verify_license(_encode(envelope), {"test-issuer": public}).status is LicenseStatus.INVALID_SIGNATURE


def test_unknown_issuer_and_wrong_key() -> None:
    envelope, public = _signed()
    assert verify_license(_encode(envelope), {}).status is LicenseStatus.UNKNOWN_ISSUER
    wrong = Ed25519PrivateKey.generate().public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    assert wrong != public
    assert verify_license(_encode(envelope), {"test-issuer": wrong}).status is LicenseStatus.INVALID_SIGNATURE


@pytest.mark.parametrize(
    "document",
    [
        b'{"schema_version":1,"schema_version":1}',
        b'{"payload":{"max_servers":1,"max_servers":2}}',
        b'{',
        b'\xff',
        b' ',
        b'x' * 65537,
        b'{"schema_version":1.0}',
        b'{"schema_version":NaN}',
    ],
)
def test_invalid_json_rejected(document: bytes) -> None:
    assert verify_license(document, {}).status is LicenseStatus.INVALID_FORMAT


def test_unknown_fields_rejected() -> None:
    envelope, public = _signed()
    envelope["payload"]["extra"] = "something"
    assert verify_license(_encode(envelope), {"test-issuer": public}).status is LicenseStatus.INVALID_FORMAT


def test_wrong_version_and_boolean_integer_rejected() -> None:
    envelope, public = _signed()
    envelope["schema_version"] = 2
    assert verify_license(_encode(envelope), {"test-issuer": public}).status is LicenseStatus.UNSUPPORTED_VERSION
    envelope["schema_version"] = True
    assert not verify_license(_encode(envelope), {"test-issuer": public}).authenticated
    envelope["schema_version"] = 1
    envelope["payload"]["max_servers"] = True
    assert not verify_license(_encode(envelope), {"test-issuer": public}).authenticated


def test_temporal_and_feature_validation() -> None:
    envelope, public = _signed()
    envelope["payload"]["expires_at"] = "2020-01-01T00:00:00Z"
    assert verify_license(_encode(envelope), {"test-issuer": public}).status is LicenseStatus.INVALID_FORMAT
    envelope["payload"] = _payload()
    envelope["payload"]["features"] = ["inventory", "inventory"]
    assert verify_license(_encode(envelope), {"test-issuer": public}).status is LicenseStatus.INVALID_FORMAT


def test_offline_verification_does_not_use_sockets(monkeypatch: pytest.MonkeyPatch) -> None:
    import socket

    def block_network(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("network access forbidden")

    envelope, public = _signed()
    monkeypatch.setattr(socket, "create_connection", block_network)
    monkeypatch.setattr(socket.socket, "connect", block_network)
    assert verify_license(_encode(envelope), {"test-issuer": public}).authenticated
