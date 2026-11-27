"""Functional and malicious-input tests for final customer report."""

from __future__ import annotations

import copy
import json
import sys

import pytest

from modules.module_02.client_evidence import build_report
from modules.module_02.client_final import build_final_report, main
from modules.module_02.snapshot import collect_manifest


def fixture(tmp_path):
    root = tmp_path / "etc"
    root.mkdir()
    (root / "same").write_text("untouched")
    (root / "changed").write_text("old")
    before = collect_manifest(root)
    (root / "changed").write_text("new")
    (root / "unplanned").write_text("extra")
    after = collect_manifest(root)
    evidence = build_report(before, after)
    declaration = {"schema_version": "sg02-expected-changes-1",
                   "expected_changes": {"created": [], "removed": [],
                                        "modified": ["changed"]}}
    return before, after, evidence, declaration


def test_final_report_discloses_mismatch(tmp_path):
    before, after, evidence, declaration = fixture(tmp_path)
    text = build_final_report(before, after, evidence, declaration)
    assert "| modified | `changed` |" in text
    assert "| created | `unplanned` |" in text
    assert "**Autorização verificada:** não" in text
    assert "**Assinatura das evidências SG02:** não" in text


def test_reject_tampered_evidence(tmp_path):
    before, after, evidence, declaration = fixture(tmp_path)
    evidence["comparison"]["counts"]["modified"] = 0
    with pytest.raises(ValueError):
        build_final_report(before, after, evidence, declaration)


def test_reject_fake_audit_context(tmp_path):
    before, after, evidence, declaration = fixture(tmp_path)
    with pytest.raises(ValueError):
        build_final_report(before, after, evidence, declaration,
                           {"verified_module00_audit": True})


def test_partial_cannot_be_promoted(tmp_path):
    before, after, _, declaration = fixture(tmp_path)
    before["complete"] = False
    evidence = build_report(before, after)
    text = build_final_report(before, after, evidence, declaration)
    assert "**Estado da cobertura:** PARTIAL" in text


def test_unsafe_declared_path(tmp_path):
    before, after, evidence, declaration = fixture(tmp_path)
    declaration["expected_changes"]["created"] = ["../../etc/shadow"]
    with pytest.raises(ValueError):
        build_final_report(before, after, evidence, declaration)


def test_cli_create_verify_tamper_and_refuse_overwrite(tmp_path, monkeypatch, capsys):
    docs = fixture(tmp_path)
    names = ("before", "after", "evidence", "declaration")
    args = ["client_final", "create"]
    for name, value in zip(names, docs):
        path = tmp_path / f"{name}.json"
        path.write_text(json.dumps(value))
        args.extend((f"--{name}", str(path)))
    report_path = tmp_path / "client-final.md"
    args.extend(("--output", str(report_path)))
    monkeypatch.setattr(sys, "argv", args)
    assert main() == 0
    assert report_path.stat().st_mode & 0o777 == 0o600
    assert main() == 2
    monkeypatch.setattr(sys, "argv", [args[0], "verify", *args[2:]])
    assert main() == 0
    report_path.write_text(report_path.read_text() + "edited")
    assert main() == 1
    assert "SG02_FINAL_REPORT=FAIL" in capsys.readouterr().out


def test_cli_refuses_output_in_audited_tree(tmp_path, monkeypatch):
    docs = fixture(tmp_path)
    args = ["client_final", "create"]
    for name, value in zip(("before", "after", "evidence", "declaration"), docs):
        path = tmp_path / f"{name}.json"
        path.write_text(json.dumps(value))
        args.extend((f"--{name}", str(path)))
    target = tmp_path / "etc" / "report.md"
    args.extend(("--output", str(target)))
    monkeypatch.setattr(sys, "argv", args)
    assert main() == 2
    assert not target.exists()


def test_cli_refuses_symlink_source(tmp_path, monkeypatch):
    docs = fixture(tmp_path)
    args = ["client_final", "create"]
    for name, value in zip(("before", "after", "evidence", "declaration"), docs):
        path = tmp_path / f"{name}.json"
        path.write_text(json.dumps(value))
        if name == "before":
            link = tmp_path / "redirect.json"
            link.symlink_to(path)
            path = link
        args.extend((f"--{name}", str(path)))
    args.extend(("--output", str(tmp_path / "final.md")))
    monkeypatch.setattr(sys, "argv", args)
    assert main() == 2
