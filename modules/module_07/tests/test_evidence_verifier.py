"""SG07 archived-original verification, including adverse-input cases."""
from __future__ import annotations

import json
from pathlib import Path
from uuid import uuid4

import pytest

from modules.module_07.baseline import (
    archive_originals,
    build_baseline,
    save_baseline,
)
from modules.module_07.evidence_verifier import verify_baseline_archive


@pytest.fixture
def archive(tmp_path: Path) -> Path:
    report = tmp_path / "lynis-report.dat"
    log = tmp_path / "lynis.log"
    report.write_bytes(b"lynis_version=3.1.2\nhardening_index=66\n")
    log.write_bytes(b"audit completed\n")
    document = build_baseline(report, log, str(uuid4()))
    destination = tmp_path / "baseline_001"
    save_baseline(document, destination)
    archive_originals(document, report, log, destination)
    return destination


def test_complete_archive_verifies(archive: Path) -> None:
    result = verify_baseline_archive(archive)
    assert result.valid
    assert len(result.checked_files) == 4
    assert result.authenticity == "NOT_VERIFIED_BY_M00"
    assert result.to_dict()["valid"] is True


def test_original_tampering_is_detected(archive: Path) -> None:
    target = archive / "lynis_log.original"
    target.write_bytes(b"malicious replacement")
    result = verify_baseline_archive(archive)
    assert not result.valid
    assert any("lynis_log:" in issue for issue in result.issues)


def test_html_tampering_is_detected(archive: Path) -> None:
    (archive / "baseline.html").write_text("changed", encoding="utf-8")
    result = verify_baseline_archive(archive)
    assert not result.valid
    assert "html_json_mismatch" in result.issues


def test_missing_original_detected(archive: Path) -> None:
    (archive / "report_dat.original").unlink()
    result = verify_baseline_archive(archive)
    assert not result.valid
    assert any("report_dat:" in issue for issue in result.issues)


def test_symlink_original_is_rejected(archive: Path) -> None:
    original = archive / "lynis_log.original"
    raw = original.read_bytes()
    original.unlink()
    replacement = archive.parent / "external.log"
    replacement.write_bytes(raw)
    original.symlink_to(replacement)
    assert not verify_baseline_archive(archive).valid


def test_symlink_archive_rejected(archive: Path) -> None:
    alias = archive.parent / "linked_archive"
    alias.symlink_to(archive, target_is_directory=True)
    assert not verify_baseline_archive(alias).valid


def test_duplicate_json_key_rejected(archive: Path) -> None:
    document = (archive / "baseline.json").read_bytes()
    (archive / "baseline.json").write_bytes(
        document.replace(b'"server_id":', b'"server_id":"fake", "server_id":')
    )
    result = verify_baseline_archive(archive)
    assert not result.valid
    assert "invalid_baseline_json" in result.issues


def test_invalid_hash_metadata_rejected(archive: Path) -> None:
    path = archive / "baseline.json"
    doc = json.loads(path.read_text(encoding="utf-8"))
    doc["original_files"]["report_dat"]["sha256"] = "not-a-hash"
    path.write_text(json.dumps(doc), encoding="utf-8")
    result = verify_baseline_archive(archive)
    assert not result.valid
    assert "report_dat:invalid_sha256_metadata" in result.issues


def test_missing_archive_rejected(tmp_path: Path) -> None:
    assert not verify_baseline_archive(tmp_path / "missing").valid


def test_check_is_read_only(archive: Path) -> None:
    initial = {p.name: p.read_bytes() for p in archive.iterdir()}
    assert verify_baseline_archive(archive).valid
    assert {p.name: p.read_bytes() for p in archive.iterdir()} == initial


def test_nan_json_rejected_without_exception(archive: Path) -> None:
    path = archive / "baseline.json"
    content = path.read_bytes()
    path.write_bytes(content.replace(b'"inventory": null', b'"inventory": NaN'))
    result = verify_baseline_archive(archive)
    assert not result.valid
    assert "invalid_baseline_json" in result.issues


def test_forged_size_fails_closed(archive: Path) -> None:
    path = archive / "baseline.json"
    document = json.loads(path.read_bytes())
    document["original_files"]["report_dat"]["size"] = True
    path.write_text(json.dumps(document), encoding="utf-8")
    result = verify_baseline_archive(archive)
    assert not result.valid
    assert "report_dat:invalid_original_size" in result.issues
