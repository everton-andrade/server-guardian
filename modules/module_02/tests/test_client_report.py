"""Client report tests run with isolated temporary files only."""

from __future__ import annotations

import json
import sys

import pytest

from modules.module_02.client_evidence import build_report
from modules.module_02.client_report import _read_report, build_markdown, main
from modules.module_02.snapshot import collect_manifest


def source_pair(tmp_path):
    root = tmp_path / "etc"
    root.mkdir()
    (root / "unchanged").write_text("same")
    (root / "changed").write_text("old")
    (root / "removed").write_text("gone")
    before = collect_manifest(root)
    (root / "changed").write_text("new")
    (root / "removed").unlink()
    (root / "created").write_text("new")
    after = collect_manifest(root)
    return before, after


def test_report_lists_real_changes(tmp_path):
    before, after = source_pair(tmp_path)
    content = build_markdown(before, after, build_report(before, after))
    assert "| created | `created` |" in content
    assert "| modified | `changed` |" in content
    assert "| removed | `removed` |" in content
    assert "não determinada" in content


def test_evidence_mismatch_rejected(tmp_path):
    before, after = source_pair(tmp_path)
    evidence = build_report(before, after)
    after["records"]["changed"]["sha256"] = "0" * 64
    with pytest.raises(ValueError):
        build_markdown(before, after, evidence)


def test_incomplete_is_not_pass(tmp_path):
    before, after = source_pair(tmp_path)
    before["complete"] = False
    before["problems"].append({"path": "secret", "error": "PermissionError"})
    content = build_markdown(before, after, build_report(before, after))
    assert "**Estado da cobertura:** PARTIAL" in content
    assert "quantidade é desconhecida" in content


def test_control_character_refused(tmp_path):
    before, after = source_pair(tmp_path)
    before["records"]["unsafe\nname"] = before["records"]["unchanged"]
    evidence = build_report(before, after)
    with pytest.raises(ValueError):
        build_markdown(before, after, evidence)


def test_cli_create_verify_tamper_and_no_overwrite(tmp_path, monkeypatch, capsys):
    before, after = source_pair(tmp_path)
    evidence = build_report(before, after)
    paths = [tmp_path / name for name in ("before.json", "after.json", "evidence.json")]
    for path, data in zip(paths, (before, after, evidence)):
        path.write_text(json.dumps(data))
    out = tmp_path / "client.md"
    argv = ["client_report", "create", "--before", str(paths[0]),
            "--after", str(paths[1]), "--evidence", str(paths[2]),
            "--output", str(out)]
    monkeypatch.setattr(sys, "argv", argv)
    assert main() == 0
    assert out.stat().st_mode & 0o777 == 0o600
    assert main() == 2
    monkeypatch.setattr(sys, "argv", [argv[0], "verify", *argv[2:]])
    assert main() == 0
    out.write_text(_read_report(out) + "tampered")
    assert main() == 1
    assert "SG02_CLIENT_REPORT=FAIL" in capsys.readouterr().out


def test_output_inside_target_refused(tmp_path, monkeypatch):
    before, after = source_pair(tmp_path)
    evidence = build_report(before, after)
    paths = [tmp_path / name for name in ("a.json", "b.json", "c.json")]
    for path, data in zip(paths, (before, after, evidence)):
        path.write_text(json.dumps(data))
    out = tmp_path / "etc" / "client.md"
    monkeypatch.setattr(sys, "argv", ["client_report", "create", "--before", str(paths[0]),
                                     "--after", str(paths[1]), "--evidence", str(paths[2]),
                                     "--output", str(out)])
    assert main() == 2
    assert not out.exists()
