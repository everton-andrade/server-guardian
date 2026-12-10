"""External baseline import tests using explicit synthetic fixtures."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from uuid import uuid4

import pytest

from modules.module_07.external_baseline import ExternalBaselineError, import_external


def _fixtures(tmp_path: Path, index: int = 56) -> tuple[Path, Path, Path]:
    report = tmp_path / "lynis-report.dat"
    log = tmp_path / "lynis.log"
    manifest = tmp_path / "SHA256SUMS"
    report.write_text(f"hardening_index={index}\nlynis_version=3.0.7\nwarning[]=SAMPLE\n", encoding="utf-8")
    log.write_bytes(b"SYNTHETIC TEST LOG\n")
    hashes = [f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}"
              for path in (log, report)]
    manifest.write_text("\n".join(hashes) + "\n", encoding="ascii")
    return report, log, manifest


def _import(tmp_path: Path, index: int = 56) -> dict[str, object]:
    report, log, manifest = _fixtures(tmp_path)
    return import_external(report, log, manifest, tmp_path / "BASELINE_001", str(uuid4()), index)


def test_realistic_import_preserves_origins(tmp_path: Path) -> None:
    result = _import(tmp_path)
    assert result["index"] == 56
    assert result["source"] == "external_lab_audit"
    assert result["signed"] is False
    archive = tmp_path / "BASELINE_001"
    data = json.loads((archive / "baseline.json").read_text())
    assert data["execution"]["broker_executed"] is False
    assert (archive / "report_dat.original").read_bytes() == (tmp_path / "lynis-report.dat").read_bytes()
    assert (archive / "lynis_log.original").read_bytes() == (tmp_path / "lynis.log").read_bytes()
    assert (archive / "baseline.html").exists()


def test_reject_other_vm_index(tmp_path: Path) -> None:
    with pytest.raises(ExternalBaselineError, match="reported_hardening_index_mismatch"):
        _import(tmp_path, index=58)
    assert not (tmp_path / "BASELINE_001").exists()


def test_detect_modified_report(tmp_path: Path) -> None:
    report, log, manifest = _fixtures(tmp_path)
    report.write_text("hardening_index=58\nlynis_version=3.0.7\n")
    with pytest.raises(ExternalBaselineError, match="sha256_mismatch"):
        import_external(report, log, manifest, tmp_path / "BASELINE_001", str(uuid4()), 56)


def test_reject_manifest_path_escape(tmp_path: Path) -> None:
    report, log, manifest = _fixtures(tmp_path)
    manifest.write_text("0" * 64 + "  ../lynis.log\n")
    with pytest.raises(ExternalBaselineError, match="invalid_sha256_manifest"):
        import_external(report, log, manifest, tmp_path / "BASELINE_001", str(uuid4()), 56)


def test_no_overwrite(tmp_path: Path) -> None:
    report, log, manifest = _fixtures(tmp_path)
    dest = tmp_path / "BASELINE_001"
    dest.mkdir()
    with pytest.raises(ExternalBaselineError, match="destination_already_exists"):
        import_external(report, log, manifest, dest, str(uuid4()), 56)
