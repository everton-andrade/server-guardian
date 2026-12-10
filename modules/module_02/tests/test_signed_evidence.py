"""Signature-binding tests using a deliberately isolated M00 verification stub."""
from __future__ import annotations

import base64
import copy
import sys
import types
from uuid import uuid4

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from modules.module_02.adapters.sg00_signing import (
    digest, sign_manifest, verify_envelope,
)
from modules.module_02.evidence import canonical_bytes


def identity_fixture(monkeypatch):
    private_key = Ed25519PrivateKey.generate()
    public = {"id": str(uuid4()), "role": "agent", "public_key": "test"}
    bridge = types.ModuleType("sg00.sg02_bridge")

    def verify_evidence(bundle, agent, expected):
        if agent != public or any(bundle["record"].get(k) != v for k, v in expected.items()):
            return False
        try:
            private_key.public_key().verify(
                base64.b64decode(bundle["signature"], validate=True),
                canonical_bytes(bundle["record"]),
            )
            return True
        except (ValueError, TypeError):
            return False

    bridge.verify_evidence = verify_evidence
    monkeypatch.setitem(sys.modules, "sg00.sg02_bridge", bridge)

    def signer(execution_id, manifest_hash, before, after, comparison):
        record = {"server_id": public["id"], "execution_id": execution_id,
                  "manifest_sha256": manifest_hash, "before_sha256": before,
                  "after_sha256": after, "comparison_sha256": comparison}
        signature = base64.b64encode(private_key.sign(canonical_bytes(record))).decode()
        return {"record": record, "signature": signature}

    return public, signer


def manifest():
    return {"execution_id": str(uuid4()), "before_sha256": "a" * 64,
            "after_sha256": "b" * 64, "comparison_sha256": "c" * 64,
            "authorization_verified": False}


def test_sign_and_verify(monkeypatch):
    public, signer = identity_fixture(monkeypatch)
    data = manifest()
    envelope = sign_manifest(data, signer, public)
    assert verify_envelope(envelope, data, public)
    assert envelope["authorization_verified"] is False
    assert envelope["manifest_sha256"] == digest(data)


@pytest.mark.parametrize("path,value", [
    (("manifest_sha256",), "0" * 64),
    (("module00_bundle", "record", "after_sha256"), "f" * 64),
    (("module00_bundle", "signature"), "invalid"),
    (("authorization_verified",), True),
])
def test_tampering_rejected(monkeypatch, path, value):
    public, signer = identity_fixture(monkeypatch)
    data = manifest()
    changed = copy.deepcopy(sign_manifest(data, signer, public))
    node = changed
    for key in path[:-1]:
        node = node[key]
    node[path[-1]] = value
    assert not verify_envelope(changed, data, public)


def test_signer_unavailable_fails(monkeypatch):
    public, signer = identity_fixture(monkeypatch)
    def unavailable(*args):
        raise OSError("offline")
    with pytest.raises(OSError):
        sign_manifest(manifest(), unavailable, public)


def test_wrong_agent_fails(monkeypatch):
    public, signer = identity_fixture(monkeypatch)
    data = manifest()
    signed = sign_manifest(data, signer, public)
    other = {**public, "id": str(uuid4())}
    assert not verify_envelope(signed, data, other)
