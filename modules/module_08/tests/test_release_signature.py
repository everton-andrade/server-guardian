"""SG08-C03-P3: offline detached release signatures and tamper checks."""

from __future__ import annotations

import json
import base64
import hashlib
from pathlib import Path

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from modules.module_08.distribution.release_bundle import create_bundle
from modules.module_08.distribution.release_signature import (
    verify_signed_release, signed_release_payload,
)


def _fixture(tmp_path: Path) -> tuple[Path, Path, dict[str, bytes]]:
    stage = tmp_path / "stage" / "modules" / "module_08"
    stage.mkdir(parents=True)
    (stage / "__init__.py").write_text("# test\n", encoding="utf-8")
    archive = tmp_path / "client.zip"
    assert create_bundle(tmp_path / "stage", archive).passed
    key = Ed25519PrivateKey.generate()
    trusted = {"sg08-release-test": key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)}
    attestation = tmp_path / "release.json"
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    signature = key.sign(signed_release_payload("sg08-release-test", digest))
    document = {
        "schema_version": 1, "kind": "sg08-client-component",
        "key_id": "sg08-release-test", "release_sha256": digest,
        "signature": base64.urlsafe_b64encode(signature).rstrip(b"=").decode(),
    }
    attestation.write_text(json.dumps(document), encoding="ascii")
    return archive, attestation, trusted


def test_signed_release(tmp_path: Path) -> None:
    archive, proof, trusted = _fixture(tmp_path)
    outcome = verify_signed_release(archive, proof, trusted)
    assert outcome.valid and outcome.key_id == "sg08-release-test"


def test_unknown_key(tmp_path: Path) -> None:
    archive, proof, _ = _fixture(tmp_path)
    assert not verify_signed_release(archive, proof, {}).valid


def test_changed_bundle(tmp_path: Path) -> None:
    archive, proof, trusted = _fixture(tmp_path)
    with archive.open("ab") as output:
        output.write(b"tamper")
    assert not verify_signed_release(archive, proof, trusted).valid


@pytest.mark.parametrize("field,value", [
    ("release_sha256", "0" * 64),
    ("key_id", "other-key"),
    ("kind", "not-sg08"),
    ("schema_version", 2),
    ("signature", "A" * 86),
])
def test_changed_attestation(tmp_path: Path, field: str, value: object) -> None:
    archive, proof, trusted = _fixture(tmp_path)
    doc = json.loads(proof.read_text())
    doc[field] = value
    proof.write_text(json.dumps(doc))
    assert not verify_signed_release(archive, proof, trusted).valid


def test_duplicate_fields(tmp_path: Path) -> None:
    archive, proof, trusted = _fixture(tmp_path)
    content = proof.read_text()
    proof.write_text(content[:-1] + ',"key_id":"sg08-release-test"}')
    assert not verify_signed_release(archive, proof, trusted).valid


def test_attestation_symlink(tmp_path: Path) -> None:
    archive, proof, trusted = _fixture(tmp_path)
    link = tmp_path / "link.json"
    link.symlink_to(proof)
    assert not verify_signed_release(archive, link, trusted).valid


def test_attestation_oversized(tmp_path: Path) -> None:
    archive, proof, trusted = _fixture(tmp_path)
    proof.write_bytes(b"A" * 3000)
    assert not verify_signed_release(archive, proof, trusted).valid


