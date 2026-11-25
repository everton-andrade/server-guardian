"""Block 06 export contract, privacy, integrity, and error handling."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

import pytest

from modules.module_01.cli.main import run


def test_export_and_digest(tmp_path: Path) -> None:
    dest = tmp_path / "report.json"
    assert run(["--export-json", str(dest), "--no-color"]) == 0
    report = json.loads(dest.read_text(encoding="utf-8"))
    assert report["schema_version"] == "sg01.presentation_report.v1"
    assert report["assurance"].startswith("NOT VERIFIED")
    assert report["inputs"]["dashboard"] == "simulated"
    checksum = hashlib.sha256(dest.read_bytes()).hexdigest()
    assert (tmp_path / "report.json.sha256").read_text().startswith(checksum)
    assert dest.stat().st_mode & 0o777 == 0o600
    assert (tmp_path / "report.json.sha256").stat().st_mode & 0o777 == 0o600


def test_no_overwrite(tmp_path: Path) -> None:
    dest = tmp_path / "report.json"
    dest.write_text("original", encoding="utf-8")
    assert run(["--export-json", str(dest)]) == 2
    assert dest.read_text(encoding="utf-8") == "original"


def test_sidecar_no_overwrite(tmp_path: Path) -> None:
    dest = tmp_path / "report.json"
    sha = tmp_path / "report.json.sha256"
    sha.write_text("important", encoding="utf-8")
    assert run(["--export-json", str(dest)]) == 2
    assert not dest.exists()
    assert sha.read_text(encoding="utf-8") == "important"


def test_invalid_destination(tmp_path: Path) -> None:
    assert run(["--export-json", str(tmp_path / "report.txt")]) == 2
    assert run(["--export-json", str(tmp_path / "absent" / "a.json")]) == 2


def test_symlink_destination(tmp_path: Path) -> None:
    target = tmp_path / "target"
    target.write_text("untouched", encoding="utf-8")
    dest = tmp_path / "report.json"
    dest.symlink_to(target)
    assert run(["--export-json", str(dest)]) == 2
    assert target.read_text() == "untouched"
