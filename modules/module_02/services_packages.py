"""Bounded, read-only inventories of systemd units and dpkg packages.

Installed unit files, runtime units, and enabled units are distinct facts.
An unqueryable systemd manager is not evidence that a service is stopped.
"""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from typing import Any

from .contracts import SCHEMA_VERSION, field, utc_now

MAX_BYTES = 8_000_000
MAX_ITEMS = 50000
TIMEOUT_SECONDS = 15
COMMANDS: dict[str, tuple[str, ...]] = {
    "unit_files": ("systemctl", "list-unit-files", "--type=service", "--all", "--no-legend", "--no-pager", "--plain"),
    "runtime_units": ("systemctl", "list-units", "--type=service", "--all", "--no-legend", "--no-pager", "--plain"),
    "packages": ("dpkg-query", "-W", "-f=${binary:Package}\t${Version}\t${Architecture}\t${db:Status-Abbrev}\n"),
}


def run_fixed_query(name: str) -> str:
    """Execute only a listed query; never invoke a shell or accept custom args."""
    if name not in COMMANDS:
        raise ValueError("Unknown query")
    executable, *args = COMMANDS[name]
    resolved = shutil.which(executable)
    if resolved is None:
        raise FileNotFoundError(f"{executable} unavailable")
    with tempfile.TemporaryFile() as output:
        completed = subprocess.run(
            (resolved, *args), stdout=output, stderr=subprocess.DEVNULL,
            check=False, timeout=TIMEOUT_SECONDS,
        )
        if completed.returncode != 0:
            raise OSError(f"{executable} query failed: exit {completed.returncode}")
        output.seek(0)
        content = output.read(MAX_BYTES + 1)
    if len(content) > MAX_BYTES:
        raise ValueError("Query output exceeds limit")
    return content.decode("utf-8")


def _lines(text: str) -> list[str]:
    if not isinstance(text, str) or len(text.encode("utf-8")) > MAX_BYTES:
        raise ValueError("Invalid source text")
    lines = [line for line in text.splitlines() if line.strip()]
    if len(lines) > MAX_ITEMS:
        raise ValueError("Too many entries")
    return lines


def parse_unit_files(text: str) -> list[dict[str, str]]:
    """Identify service unit files and enablement state without guessing activity."""
    result = []
    seen: set[str] = set()
    for line in _lines(text):
        parts = line.split()
        if len(parts) not in (2, 3) or not parts[0].endswith(".service"):
            raise ValueError("Unexpected unit-file record")
        name, state = parts[:2]
        if name in seen or not state:
            raise ValueError("Duplicate or invalid service unit")
        seen.add(name)
        result.append({"name": name, "unit_file_state": state})
    return sorted(result, key=lambda row: row["name"])


def parse_runtime_units(text: str) -> list[dict[str, str]]:
    """Parse `systemctl list-units` (description may contain spaces)."""
    result = []
    seen: set[str] = set()
    for line in _lines(text):
        clean = line.strip().removeprefix("● ")
        parts = clean.split(maxsplit=4)
        if len(parts) < 4 or not parts[0].endswith(".service"):
            raise ValueError("Unexpected runtime unit record")
        name, load, active, sub = parts[:4]
        if name in seen:
            raise ValueError("Duplicate runtime unit")
        seen.add(name)
        result.append({"name": name, "load": load, "active": active, "sub": sub})
    return sorted(result, key=lambda row: row["name"])


def parse_packages(text: str) -> list[dict[str, str]]:
    """Return only installed dpkg entries, preserving name/version/architecture."""
    result = []
    seen: set[str] = set()
    for line in _lines(text):
        parts = line.split("\t")
        if len(parts) != 4:
            raise ValueError("Unexpected dpkg-query record")
        name, version, architecture, status = parts
        if not name or not version or not architecture or len(status) < 2:
            raise ValueError("Invalid package record")
        if status[:2] != "ii":
            continue
        if name in seen:
            raise ValueError("Duplicate installed package")
        seen.add(name)
        result.append({"name": name, "version": version, "architecture": architecture})
    return sorted(result, key=lambda row: row["name"])


def _observe(query: str, parser: Any) -> dict[str, Any]:
    try:
        return field(parser(run_fixed_query(query)), "collected", " ".join(COMMANDS[query]),
                     "services_packages")
    except PermissionError:
        status = "permission_denied"
    except FileNotFoundError:
        status = "unavailable"
    except (subprocess.TimeoutExpired, OSError, ValueError, TypeError, UnicodeError):
        status = "error"
    return field(None, status, " ".join(COMMANDS[query]), "services_packages",
                 "Query could not be verified")


def collect_services_packages() -> dict[str, Any]:
    """Collect independent facts, never infer service state from installation."""
    observations = {
        "service_unit_files": _observe("unit_files", parse_unit_files),
        "service_runtime_units": _observe("runtime_units", parse_runtime_units),
        "installed_packages": _observe("packages", parse_packages),
    }
    return {"schema_version": SCHEMA_VERSION, "collected_at": utc_now(),
            "observations": observations,
            "complete": all(item["status"] == "collected" for item in observations.values())}
