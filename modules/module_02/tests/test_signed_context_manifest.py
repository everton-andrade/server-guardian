"""Regression for signed reports created with optional M00 audit context."""
from __future__ import annotations

import hashlib
import json
import sys
from uuid import uuid4

import pytest

from modules.module_02.adapters import sg00_signing
from modules.module_02.client_evidence import build_report
from modules.module_02.client_final import build_final_report, main
from modules.module_02.evidence import canonical_bytes
from modules.module_02.snapshot import collect_manifest


def _scenario(tmp_path, with_context):
    root = tmp_path / "audited"
    root.mkdir()
    (root / "setting").write_text("unchanged", encoding="utf-8")
    before = collect_manifest(root)
    after = collect_manifest(root)
    evidence = build_report(before, after)
    declaration = {
        "schema_version": "sg02-expected-changes-1",
        "expected_changes": {"created": [], "removed": [], "modified": []},
    }
    context = None
    if with_context:
        context = {
            "schema_version": "sg02-audit-context-1",
            "verified_module00_audit": True,
            "sg02_evidence_sha256": hashlib.sha256(
                canonical_bytes(evidence)
            ).hexdigest(),
            "module00_manifest_hash": "a" * 64,
            "binding_status": "context_only_not_signed",
            "sg02_signature_status": "unsigned",
        }
    paths = {}
    for name, data in (
        ("before", before), ("after", after),
        ("evidence", evidence), ("declaration", declaration),
    ):
        path = tmp_path / (name + ".json")
        path.write_text(json.dumps(data), encoding="utf-8")
        paths[name] = path
    report = tmp_path / "client-final.md"
    report.write_text(
        build_final_report(before, after, evidence, declaration, context),
        encoding="utf-8",
    )
    paths["output"] = report
    paths["signed-envelope"] = tmp_path / "envelope.json"
    if context:
        path = tmp_path / "signed-context.json"
        path.write_text(json.dumps(context), encoding="utf-8")
        paths["signed-context"] = path
    return paths


def _argv(paths, action, execution_id):
    argv = ["client_final", action]
    for key, path in paths.items():
        argv += ["--" + key, str(path)]
    argv += ["--execution-id", execution_id]
    return argv


@pytest.mark.parametrize("with_context", [False, True])
def test_sign_and_verify_with_optional_context(tmp_path, monkeypatch, with_context):
    paths = _scenario(tmp_path, with_context)
    execution_id = str(uuid4())

    def fake_sign(manifest):
        return {
            "schema_version": "sg02-verified-signature-1",
            "manifest": manifest,
            "manifest_sha256": sg00_signing.digest(manifest),
            "module00_bundle": {"record": {}},
            "authorization_verified": False,
        }

    monkeypatch.setattr(sg00_signing, "sign_manifest", fake_sign)
    monkeypatch.setattr(
        sg00_signing, "verify_envelope",
        lambda envelope, manifest: envelope["manifest"] == manifest,
    )
    monkeypatch.setattr(sys, "argv", _argv(paths, "sign", execution_id))
    assert main() == 0
    assert paths["signed-envelope"].exists()
    monkeypatch.setattr(sys, "argv", _argv(paths, "verify-signed", execution_id))
    assert main() == 0

    if with_context:
        original = json.loads(paths["signed-context"].read_text())
        original["module00_manifest_hash"] = "b" * 64
        paths["signed-context"].write_text(json.dumps(original))
        assert main() == 2
