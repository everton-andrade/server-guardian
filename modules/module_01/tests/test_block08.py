"""SG01 package self-check and read-only CLI acceptance."""
from pathlib import Path

from modules.module_01.adapters.self_check import check_fixtures
from modules.module_01.cli.main import run

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures"


def test_self_check_fixtures():
    result = check_fixtures(FIXTURES)
    assert result.successful
    assert len(result.checks) == 5


def test_self_check_missing_dir(tmp_path):
    result = check_fixtures(tmp_path)
    assert not result.successful
    assert result.failure == "DashboardDataError"


def test_cli_self_check(capsys):
    assert run(["--self-check", "--no-color"]) == 0
    assert "SG01_SELF_CHECK=PASS" in capsys.readouterr().out


def test_non_interactive(capsys):
    assert run(["--non-interactive", "--no-color"]) == 0
    assert "SERVER GUARDIAN" in capsys.readouterr().out
