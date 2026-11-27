"""License-only presentation; no SG08 authorization semantics."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from modules.module_01.adapters.license_json import load_license
from modules.module_01.cli.main import run
from modules.module_01.models.license import LicenseDataError, LicenseSummary

FIXTURE = Path(__file__).resolve().parent.parent / "fixtures" / "license.json"


def test_simulated_license(capsys: pytest.CaptureFixture[str]) -> None:
    assert run(["--license-only", "--no-color"]) == 0
    out = capsys.readouterr().out
    assert "SIMULATED" in out and "does not verify" in out


def test_unverified_license(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    p = tmp_path / "license.json"
    payload = json.loads(FIXTURE.read_text())
    payload.update(source="external_unverified", status="active")
    p.write_text(json.dumps(payload))
    assert run(["--license-json", str(p), "--license-only", "--no-color"]) == 0
    out = capsys.readouterr().out
    assert "AUTHENTICITY NOT VERIFIED" in out
    assert "ACTIVE" in out


@pytest.mark.parametrize("change", [
    {"source": "verified"}, {"status": "valid"}, {"status": True},
    {"expires_at": "2026-11-17"}, {"expires_at": "not-a-date"},
    {"product": "abc\x1b[31m"}, {"private_key": "secret"},
    {"schema_version": "sg08.license.v1"},
])
def test_reject_license(change: dict[str, object]) -> None:
    data = json.loads(FIXTURE.read_text())
    data.update(change)
    with pytest.raises(LicenseDataError):
        LicenseSummary.parse(data, simulated=True)


def test_symlink_and_duplicate(tmp_path: Path) -> None:
    link = tmp_path / "link.json"
    link.symlink_to(FIXTURE)
    with pytest.raises(LicenseDataError):
        load_license(link, simulated=True)
    dup = tmp_path / "dup.json"
    dup.write_text('{"source":"simulated","source":"simulated"}')
    with pytest.raises(LicenseDataError):
        load_license(dup, simulated=True)


def test_too_large(tmp_path: Path) -> None:
    p = tmp_path / "huge.json"
    p.write_bytes(b" " * (16 * 1024 + 1))
    with pytest.raises(LicenseDataError):
        load_license(p)
