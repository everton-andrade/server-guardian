"""Read-only SSH, firewall and audit observations for Ubuntu Server 22.04.

Installation, systemd activity, firewall enforcement and daemon configuration are
independent facts. No probe elevates privileges or changes the target host.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
from typing import Any

from .contracts import SCHEMA_VERSION, field, utc_now

_TIMEOUT = 7
_MAX_BYTES = 131072
_QUERIES: dict[str, tuple[str, ...]] = {
    "ufw": ("ufw", "status"),
    "ssh_config": ("sshd", "-T"),
    "ssh_service": ("systemctl", "is-active", "ssh.service"),
    "ssh_socket": ("systemctl", "is-active", "ssh.socket"),
    "ufw_service": ("systemctl", "is-active", "ufw.service"),
    "nftables_service": ("systemctl", "is-active", "nftables.service"),
    "firewalld_service": ("systemctl", "is-active", "firewalld.service"),
    "auditd_service": ("systemctl", "is-active", "auditd.service"),
    "fail2ban_service": ("systemctl", "is-active", "fail2ban.service"),
}
_TOOLS = ("ufw", "nft", "iptables", "ip6tables", "sshd", "ssh",
          "auditctl", "auditd", "ausearch", "fail2ban-client", "lynis")
_STATES = frozenset({"active", "inactive", "failed", "activating", "deactivating"})
_PORT = re.compile(r"^[0-9]{1,5}$")


def run_security_query(name: str) -> tuple[str, int]:
    """Execute an allowlisted, bounded query without a shell."""
    if name not in _QUERIES:
        raise ValueError("Unknown security query")
    binary, *arguments = _QUERIES[name]
    resolved = shutil.which(binary)
    if resolved is None:
        raise FileNotFoundError(binary)
    with tempfile.TemporaryFile() as stdout:
        process = subprocess.run(
            (resolved, *arguments), stdout=stdout, stderr=subprocess.DEVNULL,
            timeout=_TIMEOUT, check=False,
        )
        stdout.seek(0)
        data = stdout.read(_MAX_BYTES + 1)
    if len(data) > _MAX_BYTES:
        raise ValueError("Query output too large")
    return data.decode("utf-8"), process.returncode


def parse_systemd_activity(text: str, exit_code: int) -> str:
    """Accept documented inactive exit codes without treating them as errors."""
    state = text.strip()
    if state not in _STATES or exit_code not in (0, 3):
        raise ValueError("Unrecognized systemd activity response")
    if (exit_code == 0) != (state == "active"):
        raise ValueError("Contradictory systemd status")
    return state


def parse_ufw_status(text: str, exit_code: int) -> str:
    """Recognize only explicit UFW status; no assumption from installation."""
    if exit_code != 0:
        raise PermissionError("UFW status was not accessible")
    first_line = text.strip().splitlines()
    if not first_line:
        raise ValueError("Empty UFW status")
    status = first_line[0].strip()
    if status == "Status: active":
        return "active"
    if status == "Status: inactive":
        return "inactive"
    raise ValueError("Unrecognized UFW status")


def parse_sshd_config(text: str, exit_code: int) -> dict[str, Any]:
    """Parse default-context sshd -T port output, not the active socket port."""
    if exit_code != 0:
        raise PermissionError("sshd -T could not verify configuration")
    ports: set[int] = set()
    for line in text.splitlines():
        key, separator, value = line.strip().partition(" ")
        if key != "port":
            continue
        token = value.strip()
        if not separator or not _PORT.fullmatch(token):
            raise ValueError("Invalid sshd port")
        port = int(token)
        if not 1 <= port <= 65535:
            raise ValueError("Invalid sshd port range")
        ports.add(port)
    if not ports:
        raise ValueError("No SSH port reported")
    return {"default_context_ports": sorted(ports), "is_effective_listener": False}


def _observe(name: str) -> dict[str, Any]:
    source = " ".join(_QUERIES[name])
    try:
        text, exit_code = run_security_query(name)
        if name == "ufw":
            value: Any = parse_ufw_status(text, exit_code)
        elif name == "ssh_config":
            value = parse_sshd_config(text, exit_code)
        else:
            value = parse_systemd_activity(text, exit_code)
        return field(value, "collected", source, "security")
    except FileNotFoundError:
        status = "unavailable"
    except PermissionError:
        status = "permission_denied"
    except (OSError, ValueError, UnicodeError, subprocess.TimeoutExpired):
        status = "error"
    return field(None, status, source, "security", "Query not verifiable")


def collect_security() -> dict[str, Any]:
    """Collect independent security signals without inferring enforcement."""
    observations = {name: _observe(name) for name in _QUERIES}
    tools = {name: shutil.which(name) is not None for name in _TOOLS}
    observations["available_executables"] = field(
        tools, "collected", "PATH executable lookup", "security",
    )
    return {
        "schema_version": SCHEMA_VERSION,
        "collected_at": utc_now(),
        "observations": observations,
        "complete": all(item["status"] == "collected" for item in observations.values()),
        "notes": [
            "Executable presence does not prove that a security tool is functional.",
            "An active systemd service does not prove that firewall rules are enforced.",
            "sshd -T ports describe default configuration, not verified listening ports.",
            "Unavailable data must not be treated as evidence of a disabled control.",
        ],
    }
