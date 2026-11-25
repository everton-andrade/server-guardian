"""Receipt tests use temporary directories only."""

import json

import pytest

from modules.module_02.client_evidence import (
    _load, _write_new, build_report, verify_report,
)
from modules.module_02.snapshot import collect_manifest


def snapshots(tmp_path):
    folder = tmp_path / "target"
    folder.mkdir()
    (folder / "changed").write_text("before")
    before = collect_manifest(folder)
    (folder / "changed").write_text("after")
    after = collect_manifest(folder)
    return before, after


def test_evidence_binds_snapshots(tmp_path):
    before, after = snapshots(tmp_path)
    report = build_report(before, after)
    assert report["assurance"]["modified_observed"] == 1
    assert report["signature_status"] == "unsigned"
    assert verify_report(report, before, after)


def test_tampered_snapshot_fails(tmp_path):
    before, after = snapshots(tmp_path)
    report = build_report(before, after)
    after["records"]["changed"]["sha256"] = "0" * 64
    assert not verify_report(report, before, after)


def test_tampered_report_fails(tmp_path):
    before, after = snapshots(tmp_path)
    report = build_report(before, after)
    report["assurance"]["modified_observed"] = 0
    assert not verify_report(report, before, after)


def test_incomplete_remains_partial(tmp_path):
    before, after = snapshots(tmp_path)
    before["complete"] = False
    before["problems"].append({"path": "/hidden", "error": "PermissionError"})
    report = build_report(before, after)
    assert report["assurance"]["status"] == "PARTIAL"


def test_exclusive_permissions(tmp_path):
    path = tmp_path / "report.json"
    _write_new(path, {"a": 1})
    assert path.stat().st_mode & 0o777 == 0o600
    with pytest.raises(FileExistsError):
        _write_new(path, {"a": 2})
    assert json.loads(path.read_text()) == {"a": 1}


def test_symlink_input_refused(tmp_path):
    original = tmp_path / "original"
    original.write_text('{"a":1}')
    link = tmp_path / "link"
    link.symlink_to(original)
    with pytest.raises(OSError):
        _load(link)


def test_bad_snapshot_refused(tmp_path):
    before, after = snapshots(tmp_path)
    before.pop("problems")
    with pytest.raises(ValueError):
        build_report(before, after)


def test_oversized_input_refused(tmp_path, monkeypatch):
    from modules.module_02 import client_evidence
    f = tmp_path / "big"
    f.write_text("1234567890")
    monkeypatch.setattr(client_evidence, "MAX_INPUT_BYTES", 5)
    with pytest.raises(ValueError):
        _load(f)


def test_cli_create_verify_and_tampering(tmp_path):
    from modules.module_02.client_evidence import main
    import sys

    before, after = snapshots(tmp_path)
    before_path = tmp_path / "before.json"
    after_path = tmp_path / "after.json"
    report_path = tmp_path / "report.json"
    before_path.write_text(json.dumps(before))
    after_path.write_text(json.dumps(after))
    args = ["--before", str(before_path), "--after", str(after_path),
            "--report", str(report_path)]
    original_argv = sys.argv
    try:
        sys.argv = ["evidence", "create", *args]
        assert main() == 0
        sys.argv = ["evidence", "verify", *args]
        assert main() == 0
        report = json.loads(report_path.read_text())
        report["assurance"]["unchanged_observed"] = 200
        report_path.write_text(json.dumps(report))
        assert main() == 1
    finally:
        sys.argv = original_argv
