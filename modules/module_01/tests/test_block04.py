"""Comparison block tests, including missing and inconclusive evidence."""
from __future__ import annotations

from pathlib import Path

from modules.module_01.adapters.security_json import load_security
from modules.module_01.cli.main import run
from modules.module_01.models.comparison import compare
from modules.module_01.models.security import SecuritySnapshot

BASE = Path(__file__).resolve().parent.parent / "fixtures"


def test_comparison_changes() -> None:
    result = compare(load_security(BASE / "security_before.json", simulated=True),
                     load_security(BASE / "security_after.json", simulated=True))
    assert result.index_delta == 6
    assert {row.control_id: row.assessment for row in result.changes} == {
        "DEMO-001": "improved_reported",
        "DEMO-002": "inconclusive",
        "DEMO-003": "regressed_reported",
    }


def test_missing_control_and_index() -> None:
    original = load_security(BASE / "security_before.json", simulated=True)
    empty = SecuritySnapshot("simulated", None, "unavailable", ())
    result = compare(original, empty)
    assert result.index_delta is None
    assert all(row.assessment == "inconclusive" for row in result.changes)


def test_comparison_cli(capsys: object) -> None:
    assert run(["--comparison-only", "--no-color"]) == 0
    output = capsys.readouterr().out
    assert "SIMULATED COMPARISON" in output
    assert "improved_reported" in output


def test_comparison_requires_pair(capsys: object) -> None:
    assert run(["--comparison-only", "--before-json", "whatever.json"]) == 2
    assert "both" in capsys.readouterr().err


def test_comparison_source_rejects_fixture_as_external(capsys: object) -> None:
    assert run(["--comparison-only", "--before-json", str(BASE / "security_before.json"),
                "--after-json", str(BASE / "security_after.json")]) == 2
