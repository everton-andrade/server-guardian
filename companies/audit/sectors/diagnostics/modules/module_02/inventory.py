"""Operating-system, kernel and architecture observations."""

from __future__ import annotations

import platform
import re
from pathlib import Path
from typing import Any

from .contracts import SCHEMA_VERSION, field, utc_now

_OS_KEY = re.compile(r"^[A-Z][A-Z0-9_]*$")
_ALLOWED = frozenset({"ID", "VERSION_ID", "VERSION_CODENAME", "PRETTY_NAME"})


def parse_os_release(text: str) -> dict[str, str]:
    """Parse recognized os-release keys; reject duplicate or malformed entries."""
    result: dict[str, str] = {}
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if "=" not in line:
            raise ValueError("Malformed os-release assignment")
        name, raw = line.split("=", 1)
        if not _OS_KEY.fullmatch(name):
            raise ValueError("Malformed os-release key")
        if name not in _ALLOWED:
            continue
        if name in result:
            raise ValueError("Duplicate os-release key")
        value = raw.strip()
        if value.startswith(('"', "'")):
            quote = value[0]
            if len(value) < 2 or not value.endswith(quote):
                raise ValueError("Unterminated os-release quote")
            value = value[1:-1]
            if quote == '"':
                value = re.sub(r'\\([\\"$`])', r'\1', value)
        elif re.search(r"\s", value):
            raise ValueError("Unquoted whitespace in os-release")
        result[name] = value
    return result


def collect_inventory(os_release_path: Path = Path("/etc/os-release")) -> dict[str, Any]:
    """Collect basic facts without modifying the host or invoking subprocesses."""
    observations: dict[str, dict[str, Any]] = {}
    try:
        payload = os_release_path.read_bytes()
        if len(payload) > 65536:
            raise ValueError("os-release is too large")
        release = parse_os_release(payload.decode("utf-8"))
    except PermissionError:
        release = {}
        release_status, reason = "permission_denied", "Cannot read os-release"
    except (OSError, ValueError, UnicodeError):
        release = {}
        release_status, reason = "error", "Cannot parse os-release"
    else:
        release_status, reason = "unavailable", "Missing os-release value"
    for name, key in (("distribution", "ID"), ("version", "VERSION_ID"),
                      ("codename", "VERSION_CODENAME")):
        value = release.get(key)
        observations[name] = field(value, "collected" if value else release_status,
                                   str(os_release_path), "operating_system",
                                   None if value else reason)
    for name, getter in (("kernel", platform.release), ("architecture", platform.machine)):
        try:
            value = getter()
            if not value:
                raise ValueError("Empty platform value")
            observations[name] = field(value, "collected", "platform", name)
        except (OSError, ValueError) as error:
            observations[name] = field(None, "error", "platform", name, type(error).__name__)
    supported = (observations["distribution"]["value"] == "ubuntu"
                 and observations["version"]["value"] == "22.04")
    return {"schema_version": SCHEMA_VERSION, "collected_at": utc_now(),
            "supported_target": supported, "observations": observations}
