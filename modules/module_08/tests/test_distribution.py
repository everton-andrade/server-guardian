"""Commercial public-key distribution and offline CLI regression tests."""

from __future__ import annotations

import base64
import hashlib
import json
from pathlib import Path

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from modules.module_08.contracts.canonical import parse_document, signing_bytes
from modules.module_08.distribution.cli import main
from modules.module_08.distribution.trust import (
    load_trusted_keys,
    read_bounded_file,
)


def _registry(tmp_path: Path) -> tuple[Path, str, bytes]:
    public = Ed25519PrivateKey.generate().public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    encoded = base64.urlsafe_b64encode(public).rstrip(b"=").decode("ascii")
    contents = json.dumps({
        "schema_version": 1, "keys": {"test-key": encoded},
    }, sort_keys=True, separators=(",", ":")).encode("ascii")
    path = tmp_path / "trust.json"
    path.write_bytes(contents)
    return path, hashlib.sha256(contents).hexdigest(), public


def _license(tmp_path: Path, private: Ed25519PrivateKey) -> Path:
    envelope = {
        "schema_version": 1,
        "payload": {
            "license_id": "license-12345678",
            "product": "server-guardian",
            "edition": "professional",
            "issued_at": "2026-01-01T00:00:00Z",
            "not_before": "2026-01-01T00:00:00Z",
            "expires_at": "2027-01-01T00:00:00Z",
            "max_servers": 1,
            "features": ["hardening"],
            "issuer_key_id": "test-key",
        },
        "signature": "A" * 86,
    }
    unsigned = json.dumps(envelope).encode("ascii")
    signature = private.sign(signing_bytes(parse_document(unsigned)))
    envelope["signature"] = base64.urlsafe_b64encode(signature).rstrip(b"=").decode("ascii")
    path = tmp_path / "license.json"
    path.write_text(json.dumps(envelope), encoding="ascii")
    return path


def test_registry_good(tmp_path: Path) -> None:
    path, pin, public = _registry(tmp_path)
    assert load_trusted_keys(path, expected_sha256=pin) == {"test-key": public}


def test_registry_wrong_pin(tmp_path: Path) -> None:
    path, _, _ = _registry(tmp_path)
    with pytest.raises(ValueError):
        load_trusted_keys(path, expected_sha256="0" * 64)


def test_registry_tampering(tmp_path: Path) -> None:
    path, pin, _ = _registry(tmp_path)
    path.write_bytes(path.read_bytes() + b" ")
    with pytest.raises(ValueError):
        load_trusted_keys(path, expected_sha256=pin)


def test_registry_duplicate_key(tmp_path: Path) -> None:
    path, _, _ = _registry(tmp_path)
    raw = path.read_bytes().replace(b'"schema_version":1', b'"schema_version":1,"schema_version":1')
    path.write_bytes(raw)
    with pytest.raises(ValueError):
        load_trusted_keys(path, expected_sha256=hashlib.sha256(raw).hexdigest())


def test_registry_boolean_version(tmp_path: Path) -> None:
    path, _, _ = _registry(tmp_path)
    raw = path.read_bytes().replace(b'"schema_version":1', b'"schema_version":true')
    path.write_bytes(raw)
    with pytest.raises(ValueError):
        load_trusted_keys(path, expected_sha256=hashlib.sha256(raw).hexdigest())


def test_registry_invalid_key(tmp_path: Path) -> None:
    path, _, _ = _registry(tmp_path)
    value = json.loads(path.read_text())
    value["keys"]["test-key"] = "bad"
    raw = json.dumps(value).encode("ascii")
    path.write_bytes(raw)
    with pytest.raises(ValueError):
        load_trusted_keys(path, expected_sha256=hashlib.sha256(raw).hexdigest())


def test_registry_symlink_rejected(tmp_path: Path) -> None:
    path, pin, _ = _registry(tmp_path)
    link = tmp_path / "link.json"
    link.symlink_to(path)
    with pytest.raises(OSError):
        load_trusted_keys(link, expected_sha256=pin)


def test_bounded_rejects_directory(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        read_bounded_file(tmp_path, limit=8192)


def test_bounded_rejects_oversize(tmp_path: Path) -> None:
    path = tmp_path / "large"
    path.write_bytes(b"x" * 20)
    with pytest.raises(ValueError):
        read_bounded_file(path, limit=10)


def test_cli_verify_and_request(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    private = Ed25519PrivateKey.generate()
    public = private.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    value = {"schema_version": 1, "keys": {
        "test-key": base64.urlsafe_b64encode(public).rstrip(b"=").decode("ascii"),
    }}
    registry = tmp_path / "trust.json"
    registry.write_text(json.dumps(value), encoding="ascii")
    pin = hashlib.sha256(registry.read_bytes()).hexdigest()
    license_path = _license(tmp_path, private)
    prefix = ["--trusted-keys", str(registry), "--keys-sha256", pin]
    assert main([*prefix, "verify", "--license", str(license_path)]) == 0
    assert '"status": "valid_signature"' in capsys.readouterr().out
    state = tmp_path / "private"
    state.mkdir(mode=0o700)
    args = [*prefix, "request", "--license", str(license_path),
            "--identity", str(state / "identity.json"),
            "--output", str(state / "request.json")]
    assert main(args) == 0
    assert main(args) == 0
    assert (state / "request.json").exists()
    assert '"status": "request_created"' in capsys.readouterr().out


def test_cli_wrong_pin_returns_failure(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    registry, _, _ = _registry(tmp_path)
    result = main(["--trusted-keys", str(registry), "--keys-sha256", "0" * 64,
                   "verify", "--license", str(registry)])
    assert result == 1
    assert '"status": "error"' in capsys.readouterr().out


def test_cli_rejects_mutated_license(tmp_path: Path) -> None:
    private = Ed25519PrivateKey.generate()
    public = private.public_key().public_bytes(
        encoding=serialization.Encoding.Raw, format=serialization.PublicFormat.Raw,
    )
    registry = tmp_path / "registry.json"
    registry.write_text(json.dumps({"schema_version": 1, "keys": {
        "test-key": base64.urlsafe_b64encode(public).rstrip(b"=").decode("ascii"),
    }}), encoding="ascii")
    lic = _license(tmp_path, private)
    lic.write_bytes(lic.read_bytes().replace(b'"max_servers": 1', b'"max_servers": 9'))
    pin = hashlib.sha256(registry.read_bytes()).hexdigest()
    assert main(["--trusted-keys", str(registry), "--keys-sha256", pin,
                 "verify", "--license", str(lic)]) == 1


def test_cli_import_idempotent_and_status(tmp_path: Path) -> None:
    from modules.module_08.activation.contracts import (
        activation_signing_bytes,
        parse_activation,
    )

    private = Ed25519PrivateKey.generate()
    public = private.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    registry = tmp_path / "registry.json"
    registry.write_text(json.dumps({"schema_version": 1, "keys": {
        "test-key": base64.urlsafe_b64encode(public).rstrip(b"=").decode("ascii"),
    }}), encoding="ascii")
    pin = hashlib.sha256(registry.read_bytes()).hexdigest()
    license_path = _license(tmp_path, private)
    state = tmp_path / "private"
    state.mkdir(mode=0o700)
    identity = state / "identity.json"
    request_path = state / "request.json"
    activation_path = state / "activation.json"
    common = ["--trusted-keys", str(registry), "--keys-sha256", pin]
    assert main([*common, "request", "--license", str(license_path),
                 "--identity", str(identity), "--output", str(request_path)]) == 0
    request = json.loads(request_path.read_text())
    envelope = {
        "schema_version": 1,
        "payload": {
            "schema_version": 1,
            "license_id": request["license_id"],
            "installation_id": request["installation_id"],
            "activation_id": "act-" + "1" * 32,
            "issued_at": "2026-01-01T00:00:00Z",
            "issuer_key_id": "test-key",
        },
        "signature": "A" * 86,
    }
    envelope["signature"] = base64.urlsafe_b64encode(private.sign(
        activation_signing_bytes(parse_activation(json.dumps(envelope).encode("ascii"))),
    )).rstrip(b"=").decode("ascii")
    certificate = tmp_path / "certificate.json"
    certificate.write_text(json.dumps(envelope), encoding="ascii")
    import_args = [*common, "import", "--license", str(license_path),
                   "--identity", str(identity), "--certificate", str(certificate),
                   "--activation", str(activation_path)]
    assert main(import_args) == 0
    assert main(import_args) == 0
    assert main([*common, "activation-status", "--license", str(license_path),
                 "--identity", str(identity), "--activation", str(activation_path)]) == 0
    assert activation_path.stat().st_mode & 0o077 == 0


def test_cli_rejects_invalid_activation(tmp_path: Path) -> None:
    private = Ed25519PrivateKey.generate()
    public = private.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    registry = tmp_path / "registry.json"
    registry.write_text(json.dumps({"schema_version": 1, "keys": {
        "test-key": base64.urlsafe_b64encode(public).rstrip(b"=").decode("ascii"),
    }}), encoding="ascii")
    pin = hashlib.sha256(registry.read_bytes()).hexdigest()
    license_path = _license(tmp_path, private)
    state = tmp_path / "private"
    state.mkdir(mode=0o700)
    identity = state / "identity.json"
    common = ["--trusted-keys", str(registry), "--keys-sha256", pin]
    assert main([*common, "request", "--license", str(license_path),
                 "--identity", str(identity),
                 "--output", str(state / "request.json")]) == 0
    bad_certificate = tmp_path / "fake.json"
    bad_certificate.write_bytes(b"{}")
    target = state / "activation.json"
    assert main([*common, "import", "--license", str(license_path),
                 "--identity", str(identity), "--certificate", str(bad_certificate),
                 "--activation", str(target)]) == 1
    assert not target.exists()
