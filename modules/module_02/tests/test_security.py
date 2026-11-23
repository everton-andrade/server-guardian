"""Regression and negative tests for the read-only security collector."""

from __future__ import annotations

import subprocess

import pytest

from modules.module_02 import security


def test_ufw_status() -> None:
    assert security.parse_ufw_status("Status: active\n", 0) == "active"
    assert security.parse_ufw_status("Status: inactive\n", 0) == "inactive"


@pytest.mark.parametrize("payload,code", [
    ("Status: unknown\n", 0), ("", 0), ("Status: active\n", 1),
])
def test_ufw_ambiguity_rejected(payload: str, code: int) -> None:
    with pytest.raises((ValueError, PermissionError)):
        security.parse_ufw_status(payload, code)


def test_systemd_active_and_inactive() -> None:
    assert security.parse_systemd_activity("active\n", 0) == "active"
    assert security.parse_systemd_activity("inactive\n", 3) == "inactive"


@pytest.mark.parametrize("payload,code", [
    ("active", 3), ("inactive", 0), ("unknown", 3), ("active", 1),
])
def test_invalid_systemd_states(payload: str, code: int) -> None:
    with pytest.raises(ValueError):
        security.parse_systemd_activity(payload, code)


def test_sshd_config_not_claimed_effective() -> None:
    result = security.parse_sshd_config("port 22\nport 2222\n", 0)
    assert result["default_context_ports"] == [22, 2222]
    assert result["is_effective_listener"] is False


@pytest.mark.parametrize("payload,code", [
    ("port 0", 0), ("port 65536", 0), ("port ssh", 0),
    ("listenaddress 0.0.0.0", 0), ("port 22", 1),
])
def test_invalid_sshd_config(payload: str, code: int) -> None:
    with pytest.raises((ValueError, PermissionError)):
        security.parse_sshd_config(payload, code)


def test_unknown_query_denied() -> None:
    with pytest.raises(ValueError):
        security.run_security_query("arbitrary_command")


def test_independent_collector_failures(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_query(name: str) -> tuple[str, int]:
        if name == "ufw":
            raise PermissionError("Denied")
        if name == "ssh_config":
            raise FileNotFoundError("Not installed")
        if name == "auditd_service":
            raise subprocess.TimeoutExpired(cmd="systemctl", timeout=1)
        return "inactive\n", 3

    monkeypatch.setattr(security, "run_security_query", fake_query)
    monkeypatch.setattr(security.shutil, "which", lambda name: None)
    result = security.collect_security()
    obs = result["observations"]
    assert obs["ufw"]["status"] == "permission_denied"
    assert obs["ssh_config"]["status"] == "unavailable"
    assert obs["auditd_service"]["status"] == "error"
    assert obs["ssh_service"]["value"] == "inactive"
    assert obs["available_executables"]["value"]["ufw"] is False
    assert result["complete"] is False
