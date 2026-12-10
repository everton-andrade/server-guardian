"""Offline activation adversarial tests, using only ephemeral test keys."""

from __future__ import annotations

import base64
import json
import os
from pathlib import Path
from typing import Any

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from modules.module_08.activation import (
    ActivationStatus,
    check_stored_activation,
    create_activation_request,
    get_or_create_installation_id,
    import_activation,
    verify_activation,
)
from modules.module_08.activation.contracts import (
    activation_signing_bytes,
    parse_activation,
    parse_request,
)
from modules.module_08.activation.storage import (
    StorageConflictError,
    read_artifact,
    store_once,
)
from modules.module_08.contracts.canonical import parse_document, signing_bytes


def _json(value: dict[str, Any]) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode("ascii")


def _license() -> tuple[bytes, dict[str, bytes], Ed25519PrivateKey]:
    private = Ed25519PrivateKey.generate()
    public = private.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    envelope: dict[str, Any] = {
        "schema_version": 1,
        "payload": {
            "license_id": "activation-test-license",
            "product": "server-guardian",
            "edition": "professional",
            "issued_at": "2026-01-01T00:00:00Z",
            "not_before": "2026-01-01T00:00:00Z",
            "expires_at": "2027-01-01T00:00:00Z",
            "max_servers": 1,
            "features": ["hardening"],
            "issuer_key_id": "test-issuer",
        },
        "signature": "A" * 86,
    }
    signature = private.sign(signing_bytes(parse_document(_json(envelope))))
    envelope["signature"] = base64.urlsafe_b64encode(signature).rstrip(b"=").decode("ascii")
    return _json(envelope), {"test-issuer": public}, private


def _activation(
    private: Ed25519PrivateKey,
    installation_id: str,
    *,
    license_id: str = "activation-test-license",
) -> bytes:
    envelope: dict[str, Any] = {
        "schema_version": 1,
        "payload": {
            "schema_version": 1,
            "license_id": license_id,
            "installation_id": installation_id,
            "activation_id": "act-" + "b" * 32,
            "issued_at": "2026-01-02T00:00:00Z",
            "issuer_key_id": "test-issuer",
        },
        "signature": "A" * 86,
    }
    signature = private.sign(activation_signing_bytes(parse_activation(_json(envelope))))
    envelope["signature"] = base64.urlsafe_b64encode(signature).rstrip(b"=").decode("ascii")
    return _json(envelope)


def test_activation_roundtrip_idempotent(tmp_path: Path) -> None:
    license_doc, keys, private = _license()
    identity = tmp_path / "identity.json"
    target = tmp_path / "activation.json"
    request = create_activation_request(license_doc, keys, identity)
    parsed = parse_request(request)
    assert parsed.license_id == "activation-test-license"
    assert parsed.installation_id == get_or_create_installation_id(identity)
    assert identity.stat().st_mode & 0o777 == 0o600
    certificate = _activation(private, parsed.installation_id)
    result = import_activation(license_doc, certificate, keys, identity, target)
    assert result.status is ActivationStatus.VALID
    assert import_activation(license_doc, certificate, keys, identity, target).activated
    assert check_stored_activation(license_doc, keys, identity, target).activated
    assert target.stat().st_mode & 0o777 == 0o600


def test_request_requires_authenticated_license(tmp_path: Path) -> None:
    license_doc, _, _ = _license()
    with pytest.raises(ValueError):
        create_activation_request(license_doc, {}, tmp_path / "identity")
    assert not (tmp_path / "identity").exists()


def test_mismatch_installation_rejected(tmp_path: Path) -> None:
    doc, keys, private = _license()
    identity = tmp_path / "identity"
    actual = get_or_create_installation_id(identity)
    forged_for_other = _activation(private, "sg08-" + "1" * 32)
    assert actual != "sg08-" + "1" * 32
    result = import_activation(doc, forged_for_other, keys, identity, tmp_path / "activation")
    assert result.status is ActivationStatus.INSTALLATION_MISMATCH
    assert not (tmp_path / "activation").exists()


def test_mismatch_license_rejected(tmp_path: Path) -> None:
    doc, keys, private = _license()
    identity = tmp_path / "identity"
    installation = get_or_create_installation_id(identity)
    other = _activation(private, installation, license_id="another-license-123")
    result = import_activation(doc, other, keys, identity, tmp_path / "activation")
    assert result.status is ActivationStatus.LICENSE_MISMATCH


def test_modified_activation_fails_signature(tmp_path: Path) -> None:
    doc, keys, private = _license()
    identity = get_or_create_installation_id(tmp_path / "identity")
    activation = json.loads(_activation(private, identity))
    activation["payload"]["issued_at"] = "2026-01-03T00:00:00Z"
    result = verify_activation(doc, _json(activation), keys, identity)
    assert result.status is ActivationStatus.INVALID_SIGNATURE


def test_wrong_key_and_unknown_issuer(tmp_path: Path) -> None:
    doc, keys, private = _license()
    identity = get_or_create_installation_id(tmp_path / "identity")
    activation = _activation(private, identity)
    assert verify_activation(doc, activation, keys, identity).activated
    wrong_key = Ed25519PrivateKey.generate().public_key().public_bytes(
        encoding=serialization.Encoding.Raw, format=serialization.PublicFormat.Raw,
    )
    assert verify_activation(doc, activation, {"test-issuer": wrong_key}, identity).status is ActivationStatus.INVALID_LICENSE
    data = json.loads(activation)
    data["payload"]["issuer_key_id"] = "other-issuer"
    assert verify_activation(doc, _json(data), keys, identity).status is ActivationStatus.UNKNOWN_ISSUER


@pytest.mark.parametrize("raw", [
    b"{", b"\xff", b" " * 8193,
    b'{"schema_version":1,"schema_version":1}',
    b'{"schema_version":1.0}',
    b'{"schema_version":NaN}',
])
def test_malformed_activation_rejected(tmp_path: Path, raw: bytes) -> None:
    doc, keys, _ = _license()
    identity = get_or_create_installation_id(tmp_path / "identity")
    assert verify_activation(doc, raw, keys, identity).status is ActivationStatus.INVALID_ACTIVATION


def test_conflicting_document_not_overwritten(tmp_path: Path) -> None:
    doc, keys, private = _license()
    identity_path = tmp_path / "identity"
    identity = get_or_create_installation_id(identity_path)
    activation = _activation(private, identity)
    target = tmp_path / "activation"
    store_once(target, b"previous")
    result = import_activation(doc, activation, keys, identity_path, target)
    assert result.status is ActivationStatus.STORAGE_ERROR
    assert read_artifact(target) == b"previous"


def test_symlink_not_followed(tmp_path: Path) -> None:
    target = tmp_path / "outside"
    target.write_bytes(b"keep")
    link = tmp_path / "identity"
    link.symlink_to(target)
    with pytest.raises(OSError):
        get_or_create_installation_id(link)
    assert target.read_bytes() == b"keep"


def test_unsafe_permissions_rejected(tmp_path: Path) -> None:
    identity = tmp_path / "identity"
    get_or_create_installation_id(identity)
    os.chmod(identity, 0o644)
    with pytest.raises(StorageConflictError):
        get_or_create_installation_id(identity)


def test_state_rechecked_and_tampering_detected(tmp_path: Path) -> None:
    doc, keys, private = _license()
    identity_path = tmp_path / "identity"
    identity = get_or_create_installation_id(identity_path)
    activation_path = tmp_path / "activation"
    cert = _activation(private, identity)
    assert import_activation(doc, cert, keys, identity_path, activation_path).activated
    altered = json.loads(cert)
    altered["payload"]["activation_id"] = "act-" + "c" * 32
    activation_path.write_bytes(_json(altered))
    assert check_stored_activation(doc, keys, identity_path, activation_path).status is ActivationStatus.INVALID_SIGNATURE


def test_identity_corruption_is_fail_closed(tmp_path: Path) -> None:
    identity = tmp_path / "identity"
    identity.write_bytes(b"{}")
    with pytest.raises(ValueError):
        get_or_create_installation_id(identity)



def test_unsigned_request_cannot_be_reused_as_activation(tmp_path: Path) -> None:
    doc, keys, _ = _license()
    request = create_activation_request(doc, keys, tmp_path / "identity")
    identity = parse_request(request).installation_id
    assert verify_activation(doc, request, keys, identity).status is ActivationStatus.INVALID_ACTIVATION


def test_activation_signature_cannot_be_used_as_license(tmp_path: Path) -> None:
    from modules.module_08.crypto.verifier import verify_license

    doc, keys, private = _license()
    identity = get_or_create_installation_id(tmp_path / "identity")
    certificate = _activation(private, identity)
    assert not verify_license(certificate, keys).authenticated
    assert verify_activation(doc, certificate, keys, identity).activated


def test_request_extra_fields_and_boolean_versions_rejected(tmp_path: Path) -> None:
    from modules.module_08.activation.contracts import parse_request

    doc, keys, _ = _license()
    request = json.loads(create_activation_request(doc, keys, tmp_path / "identity"))
    request["schema_version"] = True
    with pytest.raises(ValueError):
        parse_request(_json(request))
    request["schema_version"] = 1
    request["operational_secret"] = "should-not-be-present"
    with pytest.raises(ValueError):
        parse_request(_json(request))


def test_identity_hardlink_rejected(tmp_path: Path) -> None:
    identity = tmp_path / "identity"
    get_or_create_installation_id(identity)
    (tmp_path / "other").hardlink_to(identity)
    with pytest.raises(StorageConflictError):
        get_or_create_installation_id(identity)


def test_activation_file_symlink_rejected(tmp_path: Path) -> None:
    doc, keys, private = _license()
    identity_path = tmp_path / "identity"
    identity = get_or_create_installation_id(identity_path)
    destination = tmp_path / "outside"
    destination.write_bytes(b"private")
    link = tmp_path / "activation"
    link.symlink_to(destination)
    result = import_activation(doc, _activation(private, identity), keys, identity_path, link)
    assert result.status is ActivationStatus.STORAGE_ERROR
    assert destination.read_bytes() == b"private"
