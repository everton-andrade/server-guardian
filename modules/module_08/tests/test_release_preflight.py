"""Offline distribution gate integration tests, with ephemeral test-only keys."""

from __future__ import annotations

import base64
import hashlib
import json
from pathlib import Path

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from modules.module_08.distribution.release_bundle import create_bundle
from modules.module_08.distribution.release_preflight import check_release, main
from modules.module_08.distribution.release_signature import signed_release_payload


def _artifacts(root: Path) -> tuple[Path, Path, Path, str]:
    staging = root / "staged"
    source = staging / "modules" / "module_08"
    source.mkdir(parents=True)
    (source / "__init__.py").write_text('"""Public client module."""\n')
    bundle = root / "client.zip"
    assert create_bundle(staging, bundle).passed
    private = Ed25519PrivateKey.generate()
    public = private.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    registry = root / "keys.json"
    registry.write_text(json.dumps({
        "schema_version": 1,
        "keys": {"release-key-1": base64.urlsafe_b64encode(public).rstrip(b"=").decode()},
    }), encoding="ascii")
    pin = hashlib.sha256(registry.read_bytes()).hexdigest()
    digest = hashlib.sha256(bundle.read_bytes()).hexdigest()
    signature = root / "release.json"
    signature.write_text(json.dumps({
        "schema_version": 1,
        "kind": "sg08-client-component",
        "key_id": "release-key-1",
        "release_sha256": digest,
        "signature": base64.urlsafe_b64encode(
            private.sign(signed_release_payload("release-key-1", digest)),
        ).rstrip(b"=").decode(),
    }), encoding="ascii")
    return bundle, signature, registry, pin


def test_signed_release_accepted(tmp_path: Path) -> None:
    args = _artifacts(tmp_path)
    assert check_release(*args)["verified"] is True


def test_command_returns_verified_status(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    bundle, sig, registry, pin = _artifacts(tmp_path)
    assert main(["--bundle", str(bundle), "--signature", str(sig),
                 "--trusted-keys", str(registry), "--keys-sha256", pin]) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "verified"


def test_wrong_registry_pin_rejected(tmp_path: Path) -> None:
    bundle, sig, registry, _ = _artifacts(tmp_path)
    assert check_release(bundle, sig, registry, "0" * 64)["verified"] is False


def test_tampered_bundle_rejected(tmp_path: Path) -> None:
    bundle, sig, registry, pin = _artifacts(tmp_path)
    with bundle.open("ab") as output:
        output.write(b"modified")
    assert check_release(bundle, sig, registry, pin)["verified"] is False


def test_tampered_signature_rejected(tmp_path: Path) -> None:
    bundle, sig, registry, pin = _artifacts(tmp_path)
    data = json.loads(sig.read_text())
    data["release_sha256"] = "0" * 64
    sig.write_text(json.dumps(data))
    assert check_release(bundle, sig, registry, pin)["verified"] is False


def test_unknown_release_key_rejected(tmp_path: Path) -> None:
    bundle, sig, registry, pin = _artifacts(tmp_path)
    data = json.loads(sig.read_text())
    data["key_id"] = "unknown-key"
    sig.write_text(json.dumps(data))
    assert check_release(bundle, sig, registry, pin)["verified"] is False


def test_missing_signature_rejected(tmp_path: Path) -> None:
    bundle, sig, registry, pin = _artifacts(tmp_path)
    sig.unlink()
    assert check_release(bundle, sig, registry, pin)["verified"] is False


def test_symlink_registry_rejected(tmp_path: Path) -> None:
    bundle, sig, registry, pin = _artifacts(tmp_path)
    alias = tmp_path / "alias.json"
    alias.symlink_to(registry)
    assert check_release(bundle, sig, alias, pin)["verified"] is False


def test_duplicate_signature_json_rejected(tmp_path: Path) -> None:
    bundle, sig, registry, pin = _artifacts(tmp_path)
    data = sig.read_text()
    sig.write_text(data.replace('"kind":', '"kind": "wrong", "kind":', 1))
    assert check_release(bundle, sig, registry, pin)["verified"] is False


def test_no_install_or_extraction(tmp_path: Path) -> None:
    bundle, sig, registry, pin = _artifacts(tmp_path)
    before = {p.name for p in tmp_path.iterdir()}
    assert check_release(bundle, sig, registry, pin)["verified"] is True
    assert {p.name for p in tmp_path.iterdir()} == before


def test_nonexistent_bundle_rejected(tmp_path: Path) -> None:
    bundle, sig, registry, pin = _artifacts(tmp_path)
    bundle.unlink()
    assert check_release(bundle, sig, registry, pin)["verified"] is False
