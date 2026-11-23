"""Positive, negative and isolation tests for service/package inventory."""

from __future__ import annotations

import subprocess

import pytest

from modules.module_02 import services_packages as sp


def test_parse_units() -> None:
    files = sp.parse_unit_files("ssh.service enabled enabled\ncron.service disabled\n")
    assert files[0] == {"name": "cron.service", "unit_file_state": "disabled"}
    assert sp.parse_runtime_units("ssh.service loaded active running OpenSSH daemon\n")[0]["sub"] == "running"


def test_units_do_not_assume_running() -> None:
    files = sp.parse_unit_files("ssh.service enabled\n")
    assert "active" not in files[0]


@pytest.mark.parametrize("payload", ["ssh.service\n", "ssh.service enabled\nssh.service disabled\n", "broken enabled\n"])
def test_invalid_unit_files(payload: str) -> None:
    with pytest.raises(ValueError):
        sp.parse_unit_files(payload)


@pytest.mark.parametrize("payload", ["ssh.service loaded\n", "ssh.service loaded active running SSH\nssh.service loaded active running SSH\n"])
def test_invalid_runtime_units(payload: str) -> None:
    with pytest.raises(ValueError):
        sp.parse_runtime_units(payload)


def test_packages_filter_uninstalled() -> None:
    result = sp.parse_packages("foo\t1.2\tamd64\tii \nbar\t1.0\tall\trc \n")
    assert result == [{"name": "foo", "version": "1.2", "architecture": "amd64"}]


@pytest.mark.parametrize("payload", ["pkg\t1\tamd64\n", "pkg\t\tamd64\tii \n", "pkg\t1\tall\tii \npkg\t1\tall\tii \n"])
def test_invalid_packages(payload: str) -> None:
    with pytest.raises(ValueError):
        sp.parse_packages(payload)


def test_unknown_query_rejected() -> None:
    with pytest.raises(ValueError):
        sp.run_fixed_query("rm")


def test_independent_failures(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_run(name: str) -> str:
        if name == "unit_files":
            raise FileNotFoundError()
        if name == "runtime_units":
            raise subprocess.TimeoutExpired(cmd="systemctl", timeout=1)
        return "foo\t1\tall\tii \n"

    monkeypatch.setattr(sp, "run_fixed_query", fake_run)
    result = sp.collect_services_packages()
    obs = result["observations"]
    assert obs["service_unit_files"]["status"] == "unavailable"
    assert obs["service_runtime_units"]["status"] == "error"
    assert obs["installed_packages"]["status"] == "collected"
    assert not result["complete"]


def test_bounded_output() -> None:
    with pytest.raises(ValueError):
        sp.parse_unit_files("a.service enabled\n" * (sp.MAX_ITEMS + 1))
