"""Contract tests for Lynis original-to-baseline semantic reconciliation."""
from __future__ import annotations

import json
from pathlib import Path
from uuid import uuid4

import pytest

from modules.module_07.baseline import _html_bytes
from modules.module_07.history import verify_export
from modules.module_07.operator import _replay
from modules.module_07.semantic_audit import (
    SemanticAuditError, export_inspection, inspect_archive,
)
from modules.module_07.semantic_cli import main


def archive(tmp_path: Path) -> Path:
    folder = tmp_path / "replay"
    _replay(Path(__file__).parent / "fixtures", folder, str(uuid4()))
    return folder / "before"


def rewrite_baseline(folder: Path, document: dict) -> None:
    (folder / "baseline.json").write_text(
        json.dumps(document, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    (folder / "baseline.html").write_bytes(_html_bytes(document))


def test_consistent_archive_reconciled(tmp_path: Path) -> None:
    result = inspect_archive(archive(tmp_path))
    assert result["semantic_consistency"] == "PASS"
    assert result["observations"]["hardening_index"] == 62
    assert result["remote_authenticity"] == "NOT_VERIFIED"


def test_export_creates_verifiable_report(tmp_path: Path) -> None:
    folder = archive(tmp_path)
    result = export_inspection(folder, tmp_path, "inspection-001")
    assert result["status"] == "CONSISTENT_UNVERIFIED_REMOTE"
    assert verify_export(tmp_path / "inspection-001")
    assert not (tmp_path / "inspection-001" / "baseline.json").exists()


def test_export_never_overwrites(tmp_path: Path) -> None:
    folder = archive(tmp_path)
    export_inspection(folder, tmp_path, "inspection-001")
    original = (tmp_path / "inspection-001" / "audit.json").read_bytes()
    with pytest.raises(ValueError):
        export_inspection(folder, tmp_path, "inspection-001")
    assert (tmp_path / "inspection-001" / "audit.json").read_bytes() == original


@pytest.mark.parametrize("field,value,issue", [
    ("hardening_index", 99, "hardening_index_mismatch"),
    ("version", "9.9.9", "lynis_version_mismatch"),
    ("warnings", [], "warnings_mismatch"),
    ("suggestions", [], "suggestions_mismatch"),
    ("records", {}, "lynis_records_mismatch"),
])
def test_detects_self_consistent_json_html_but_false_claim(
    tmp_path: Path, field: str, value: object, issue: str,
) -> None:
    folder = archive(tmp_path)
    document = json.loads((folder / "baseline.json").read_text())
    document["lynis"][field] = value
    rewrite_baseline(folder, document)
    findings = inspect_archive(folder)
    assert findings["semantic_consistency"] == "FAIL"
    assert issue in findings["issues"]


def test_corrupted_original_rejected(tmp_path: Path) -> None:
    folder = archive(tmp_path)
    (folder / "report_dat.original").write_bytes(b"bad evidence")
    with pytest.raises(SemanticAuditError, match="archive_integrity_failed"):
        inspect_archive(folder)


def test_cli_returns_nonzero_on_semantic_mismatch(tmp_path: Path, capsys: object) -> None:
    folder = archive(tmp_path)
    document = json.loads((folder / "baseline.json").read_text())
    document["lynis"]["hardening_index"] = 15
    rewrite_baseline(folder, document)
    code = main(["--archive", str(folder)])
    assert code == 2


def test_cli_returns_nonzero_on_missing_archive(tmp_path: Path) -> None:
    assert main(["--archive", str(tmp_path / "missing")]) == 2


def test_cli_inspection_output(tmp_path: Path) -> None:
    folder = archive(tmp_path)
    assert main(["--archive", str(folder), "--output-root", str(tmp_path),
                 "--inspection-id", "inspection-002"]) == 0
    assert verify_export(tmp_path / "inspection-002")


def test_symlinked_report_rejected(tmp_path: Path) -> None:
    folder = archive(tmp_path)
    original = folder / "report_dat.original"
    outside = tmp_path / "real"
    outside.write_bytes(original.read_bytes())
    original.unlink()
    original.symlink_to(outside)
    with pytest.raises(SemanticAuditError, match="archive_integrity_failed"):
        inspect_archive(folder)


def test_invalid_finding_element_fails_closed(tmp_path: Path) -> None:
    folder = archive(tmp_path)
    document = json.loads((folder / "baseline.json").read_text())
    document["lynis"]["warnings"] = [{"untrusted": "value"}]
    rewrite_baseline(folder, document)
    result = inspect_archive(folder)
    assert result["semantic_consistency"] == "FAIL"
    assert "warnings_mismatch" in result["issues"]
