"""Regression: canonical creation, signed-context consistency and mismatch hints."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from uuid import uuid4

import pytest

from modules.module_02 import signed_homologation as runner
from modules.module_02.adapters import sg00_signing
from modules.module_02.client_evidence import build_report
from modules.module_02.client_final import (
    assert_report_matches,
    build_final_report,
    main,
)
from modules.module_02.snapshot import collect_manifest


def _scenario(tmp_path: Path) -> dict[str, Path]:
    root = tmp_path / "audited"
    root.mkdir()
    (root / "sample").write_text("unchanged", encoding="utf-8")
    before = collect_manifest(root)
    after = collect_manifest(root)
    evidence = build_report(before, after)
    declaration = {
        "schema_version": "sg02-expected-changes-1",
        "expected_changes": {"created": [], "removed": [], "modified": []},
    }
    paths = {}
    for name, value in (
        ("before", before), ("after", after),
        ("evidence", evidence), ("declaration", declaration),
    ):
        path = tmp_path / f"{name}.json"
        path.write_text(json.dumps(value), encoding="utf-8")
        paths[name] = path
    paths["output"] = tmp_path / "client-final.md"
    return paths


def _invoke(monkeypatch, argv: list[str]) -> int:
    monkeypatch.setattr(sys, "argv", argv)
    return main()


def test_mismatch_identifies_first_difference_without_disclosing_values(tmp_path):
    path = tmp_path / "old.md"
    path.write_text("alpha\nOLD", encoding="utf-8")
    with pytest.raises(ValueError, match="first_difference=6 line=2 column=1"):
        assert_report_matches(path, "alpha\nNEW")
    assert path.read_text() == "alpha\nOLD"


def test_canonical_cycle_with_and_without_context(tmp_path, monkeypatch):
    paths = _scenario(tmp_path)
    context = {
        "schema_version": "sg02-audit-context-1",
        "verified_module00_audit": True,
        "sg02_evidence_sha256": sg00_signing.digest(
            json.loads(paths["evidence"].read_text())),
        "module00_manifest_hash": "a" * 64,
        "binding_status": "context_only_not_signed",
        "sg02_signature_status": "unsigned",
    }
    context_path = tmp_path / "signed-context.json"
    context_path.write_text(json.dumps(context), encoding="utf-8")
    argv = ["cli"]
    for name, path in paths.items():
        argv += ["--" + name, str(path)]
    envelope_path = tmp_path / "signed-envelope.json"
    argv += ["--signed-envelope", str(envelope_path),
             "--execution-id", str(uuid4()),
             "--signed-context", str(context_path)]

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
    assert _invoke(monkeypatch, ["cli", "create", *argv[1:]]) == 0
    assert _invoke(monkeypatch, ["cli", "sign", *argv[1:]]) == 0
    assert _invoke(monkeypatch, ["cli", "verify-signed", *argv[1:]]) == 0
    original = paths["output"].read_bytes()
    assert _invoke(monkeypatch, ["cli", "create", *argv[1:]]) == 2
    assert paths["output"].read_bytes() == original
    context["module00_manifest_hash"] = "b" * 64
    context_path.write_text(json.dumps(context), encoding="utf-8")
    assert _invoke(monkeypatch, ["cli", "verify-signed", *argv[1:]]) == 2


def test_old_vm_report_is_archived_and_new_output_is_distinct(tmp_path, monkeypatch):
    commands = []

    def fake_run(argv, timeout=600):
        commands.append(argv)
        return type("Completed", (), {"stdout": b"OLD VM REPORT", "returncode": 0})()

    monkeypatch.setattr(runner, "_run", fake_run)
    result = runner._fetch(tmp_path)
    assert (tmp_path / "client-final-vm.md").read_bytes() == b"OLD VM REPORT"
    assert result["output"] == tmp_path / "client-final.md"
    assert not result["output"].exists()
    assert len(commands) == 5


def test_context_applies_to_all_three_actions(tmp_path):
    paths = {key: tmp_path / filename for key, filename in runner.ARTIFACTS.items()}
    ctx = tmp_path / "context.json"
    for action in ("create", "sign", "verify-signed"):
        cmd = runner._command(action, paths, tmp_path / "signature", "id", ctx)
        assert cmd[cmd.index("--signed-context") + 1] == str(ctx)
        assert cmd.count("--signed-context") == 1
