"""Evidence workflow negative and regression checks."""

from pathlib import Path

import pytest

from modules.module_02.evidence_workflow import validate_output


def test_reject_destination_inside_scanned_tree(tmp_path: Path) -> None:
    target = tmp_path / "etc"
    target.mkdir()
    with pytest.raises(ValueError):
        validate_output(target, target / "snapshot.json")


def test_accept_destination_outside_scanned_tree(tmp_path: Path) -> None:
    target = tmp_path / "etc"
    target.mkdir()
    validate_output(target, tmp_path / "snapshot.json")


def test_reject_destination_inside_child_directory(tmp_path: Path) -> None:
    target = tmp_path / "etc"
    child = target / "sub"
    child.mkdir(parents=True)
    with pytest.raises(ValueError):
        validate_output(target, child / "snapshot.json")


def test_full_workflow_and_tamper_detection(tmp_path: Path, monkeypatch) -> None:
    from modules.module_02.client_evidence import _load, verify_report
    from modules.module_02.evidence_workflow import capture, report
    from modules.module_02 import evidence_workflow

    root = tmp_path / "etc"
    root.mkdir()
    (root / "test.conf").write_text("before", encoding="utf-8")
    monkeypatch.setattr(evidence_workflow, "validate_access", lambda mode, uid: None)
    first = tmp_path / "before.json"
    second = tmp_path / "after.json"
    output = tmp_path / "report.json"
    assert "COMPLETE" in capture("standard", root, first)
    (root / "test.conf").write_text("after", encoding="utf-8")
    assert "COMPLETE" in capture("standard", root, second)
    assert "DRIFT" in report("standard", first, second, output)
    assert verify_report(_load(output), _load(first), _load(second))
    tampered = _load(output)
    tampered["assurance"]["modified_observed"] = 0
    assert not verify_report(tampered, _load(first), _load(second))
    assert oct(first.stat().st_mode & 0o777) == "0o600"


def test_capture_refuses_overwrite(tmp_path: Path, monkeypatch) -> None:
    from modules.module_02.evidence_workflow import capture
    from modules.module_02 import evidence_workflow

    root = tmp_path / "etc"
    root.mkdir()
    existing = tmp_path / "existing.json"
    existing.write_text("original", encoding="utf-8")
    monkeypatch.setattr(evidence_workflow, "validate_access", lambda mode, uid: None)
    with pytest.raises(FileExistsError):
        capture("standard", root, existing)
    assert existing.read_text(encoding="utf-8") == "original"
