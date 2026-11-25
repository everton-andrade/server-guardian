"""Block 01 behavioral and adversarial tests."""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from rich.console import Console

from modules.module_01.adapters.json_fixture import load_dashboard
from modules.module_01.cli.main import run
from modules.module_01.models.dashboard import Dashboard, DashboardDataError
from modules.module_01.views.dashboard import print_dashboard

FIXTURE = Path(__file__).resolve().parent.parent / "fixtures" / "dashboard.json"


def test_fixture_and_render() -> None:
    data = load_dashboard(FIXTURE)
    console = Console(record=True, force_terminal=False, width=90)
    print_dashboard(data, console)
    output = console.export_text()
    assert "SERVER GUARDIAN" in output
    assert "SIMULATED DATA" in output
    assert "Not available" in output
    assert "unverified" in output


def test_cli_batch(capsys: pytest.CaptureFixture[str]) -> None:
    assert run(["--non-interactive", "--no-color"]) == 0
    assert "SIMULATED DATA" in capsys.readouterr().out


@pytest.mark.parametrize("key,value", [
    ("source", "real"), ("hardening_index", True), ("hardening_index", 101),
    ("status", "complete"), ("license", {"status": "valid"}),
    ("risks", {"critical": -1, "high": 0, "medium": 0, "low": 0}),
    ("server", {"hostname": "bad\x1b[31m", "distribution": "a", "kernel": "b", "architecture": "c"}),
])
def test_invalid_fields(key: str, value: object) -> None:
    payload = json.loads(FIXTURE.read_text(encoding="utf-8"))
    payload[key] = value
    with pytest.raises(DashboardDataError):
        Dashboard.from_dict(payload)


def test_duplicate_keys(tmp_path: Path) -> None:
    path = tmp_path / "duplicate.json"
    path.write_text('{"source":"simulated","source":"simulated"}', encoding="utf-8")
    with pytest.raises(DashboardDataError):
        load_dashboard(path)


def test_symlink_rejected(tmp_path: Path) -> None:
    link = tmp_path / "link.json"
    link.symlink_to(FIXTURE)
    with pytest.raises(DashboardDataError):
        load_dashboard(link)


def test_large_file_rejected(tmp_path: Path) -> None:
    path = tmp_path / "large.json"
    path.write_bytes(b" " * 65537)
    with pytest.raises(DashboardDataError):
        load_dashboard(path)


def test_cli_missing_file() -> None:
    assert run(["--fixture", "/nonexistent/sg01-missing.json", "--non-interactive"]) == 2
