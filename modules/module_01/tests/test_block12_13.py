"""Regression tests for read-only SG07 import and E2E readiness gates."""
from __future__ import annotations
import json
from pathlib import Path
import pytest
from modules.module_01.adapters.sg07_analysis import (
    SG07AnalysisError, load_sg07_analysis, parse_sg07_analysis,
)
from modules.module_01.cli.main import run
from modules.module_01.adapters.inventory_json import load_inventory
from modules.module_01.models.integration_check import assess_readiness

FIXTURE = Path(__file__).resolve().parent.parent / "fixtures/sg07_analysis_demo.json"
INVENTORY = Path(__file__).resolve().parent.parent / "fixtures/inventory.json"


def test_analysis_fixture_is_simulated():
    report = load_sg07_analysis(FIXTURE, simulated=True)
    assert report.snapshot.index == 62
    assert report.source == "simulated"


def test_reported_external_not_authenticated(tmp_path, capsys):
    path = tmp_path / "summary.json"
    path.write_bytes(FIXTURE.read_bytes())
    assert run(["--sg07-analysis-json", str(path), "--sg07-analysis-only", "--no-color"]) == 0
    output = capsys.readouterr().out
    assert "62/100" in output
    assert "UNVERIFIED" in output
    assert "NOT AUTHENTICATED" in output


def test_failed_integrity_hides_index():
    data = json.loads(FIXTURE.read_text())
    data["archive_integrity"] = "FAIL"
    result = parse_sg07_analysis(data, simulated=False)
    assert result.snapshot.index is None


@pytest.mark.parametrize("changes", [
    {"archive_integrity": "UNKNOWN"},
    {"observations": []},
    {"observations": {"hardening_index": True}},
    {"observations": {"hardening_index": 101}},
    {"observations": {"warnings": -1}},
    {"observations": {"lynis_version": "bad\nvalue"}},
    {"observations": {"suggestions": 1.2}},
])
def test_malformed_summary_rejected(changes):
    data = json.loads(FIXTURE.read_text())
    data.update(changes)
    with pytest.raises(SG07AnalysisError):
        parse_sg07_analysis(data, simulated=False)


def test_symlink_rejected(tmp_path):
    path = tmp_path / "link.json"
    path.symlink_to(FIXTURE)
    with pytest.raises(SG07AnalysisError):
        load_sg07_analysis(path)


def test_duplicate_key_rejected(tmp_path):
    path = tmp_path / "dup.json"
    path.write_text('{"archive_integrity":"PASS","archive_integrity":"FAIL","observations":{}}')
    with pytest.raises(SG07AnalysisError):
        load_sg07_analysis(path)


def test_oversize_rejected(tmp_path):
    path = tmp_path / "huge.json"
    path.write_bytes(b" " * (64 * 1024 + 1))
    with pytest.raises(SG07AnalysisError):
        load_sg07_analysis(path)


def test_readiness_never_homologates():
    inventory = load_inventory(INVENTORY, simulated=True)
    report = load_sg07_analysis(FIXTURE, simulated=True)
    gates = assess_readiness(inventory, report)
    assert gates[-1].state == "BLOCKED"
    assert gates[0].state == "BLOCKED"
    assert gates[1].state == "BLOCKED"


def test_integration_check_cli(capsys):
    assert run(["--integration-check", "--no-color"]) == 0
    output = capsys.readouterr().out
    assert "SG01_INTEGRATION_CHECK=PASS" in output
    assert "E2E_HOMOLOGATION=BLOCKED" in output


def test_cli_missing_analysis_file(capsys, tmp_path):
    assert run(["--sg07-analysis-json", str(tmp_path / "missing"),
                "--sg07-analysis-only"]) == 2
    assert "SG07 analysis unavailable" in capsys.readouterr().err


def test_cli_analysis_requires_filename(capsys):
    assert run(["--sg07-analysis-only"]) == 2
    assert "Supply --sg07-analysis-json" in capsys.readouterr().err
