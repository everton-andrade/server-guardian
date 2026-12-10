"""Tests for archive immutability and independent integrity checks."""
from __future__ import annotations

import base64
from copy import deepcopy
import hashlib
import json
from pathlib import Path

import pytest

from modules.module_03.privileged_read.archive import (
    ArchiveError, archive_report, validate_archive,
)


def _item() -> dict[str, str]:
    request = b'{"request":"signed"}'
    response = b'{"response":"signed"}'
    return {
        "verification": "VERIFIED",
        "request_b64": base64.b64encode(request).decode(),
        "response_b64": base64.b64encode(response).decode(),
        "request_sha256": hashlib.sha256(request).hexdigest(),
        "response_sha256": hashlib.sha256(response).hexdigest(),
    }


def _report() -> dict:
    return {
        "module_id": "03", "assessment": "kernel_authenticated_read_merge",
        "changes_performed": False, "execution_authorized": False,
        "e2e_status": "VERIFIED", "authenticated_count": 2,
        "evidence": {"fs.protected_hardlinks": _item(),
                     "fs.protected_symlinks": _item()},
    }


def test_archive_is_unique_and_mode_private(tmp_path: Path) -> None:
    a = archive_report(_report(), tmp_path)
    b = archive_report(_report(), tmp_path)
    assert a != b
    assert (a.stat().st_mode & 0o777) == 0o700
    assert (a / "report.json").stat().st_mode & 0o777 == 0o600
    assert validate_archive(a)["status"] == "INTEGRITY_PASS"
    assert validate_archive(a)["signature_reverified"] is False


def test_tampered_report_detected(tmp_path: Path) -> None:
    target = archive_report(_report(), tmp_path)
    (target / "report.json").write_text("{}")
    with pytest.raises(ArchiveError):
        validate_archive(target)


def test_tampered_manifest_detected(tmp_path: Path) -> None:
    target = archive_report(_report(), tmp_path)
    (target / "manifest.json").write_text('{"schema": "bad"}')
    with pytest.raises(ArchiveError):
        validate_archive(target)


def test_incomplete_rejected_before_write(tmp_path: Path) -> None:
    report = _report()
    report["e2e_status"] = "INCOMPLETE"
    with pytest.raises(ArchiveError):
        archive_report(report, tmp_path)
    assert not list(tmp_path.iterdir())


def test_unsigned_evidence_rejected(tmp_path: Path) -> None:
    report = _report()
    report["evidence"]["fs.protected_symlinks"]["verification"] = "UNVERIFIED"
    with pytest.raises(ArchiveError):
        archive_report(report, tmp_path)


def test_mismatched_hash_rejected(tmp_path: Path) -> None:
    report = _report()
    report["evidence"]["fs.protected_hardlinks"]["response_sha256"] = "0" * 64
    with pytest.raises(ArchiveError):
        archive_report(report, tmp_path)


def test_symlink_parent_rejected(tmp_path: Path) -> None:
    actual = tmp_path / "real"
    actual.mkdir()
    alias = tmp_path / "alias"
    alias.symlink_to(actual, target_is_directory=True)
    with pytest.raises(ArchiveError):
        archive_report(_report(), alias)


def test_symlink_file_rejected(tmp_path: Path) -> None:
    target = archive_report(_report(), tmp_path)
    original = target / "report.json"
    saved = tmp_path / "saved.json"
    original.rename(saved)
    original.symlink_to(saved)
    with pytest.raises(ArchiveError):
        validate_archive(target)


def test_does_not_mutate_input(tmp_path: Path) -> None:
    report = _report()
    before = deepcopy(report)
    archive_report(report, tmp_path)
    assert report == before


def test_json_canonicalized(tmp_path: Path) -> None:
    target = archive_report(_report(), tmp_path)
    raw = (target / "report.json").read_bytes()
    assert json.loads(raw)["module_id"] == "03"
    assert raw.endswith(b"\n")
