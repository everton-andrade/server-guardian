"""Read-only Linux compatibility preflight for SG08 client installs.

This check cannot certify platform operation or authorize an update.
"""
from __future__ import annotations

import argparse
import importlib.metadata
import json
import platform
import re
import sys
from pathlib import Path
from typing import Callable, Sequence

SUPPORTED: dict[str, frozenset[str]] = {
    "ubuntu": frozenset({"22.04", "24.04"}),
    "debian": frozenset({"12", "13"}),
}
MAX_RELEASE_BYTES = 8192
_REQUIRED = {"cryptography": (38, 47), "pydantic": (2, 3)}
_KEY = re.compile(r"^[A-Z][A-Z0-9_]*$")
_VALUE = re.compile(r"^[A-Za-z0-9._-]{1,80}$")


def parse_os_release(raw: bytes) -> dict[str, str]:
    """Reject ambiguous or malformed OS identity files."""
    if len(raw) > MAX_RELEASE_BYTES:
        raise ValueError("os-release too large")
    try:
        content = raw.decode("utf-8", errors="strict")
    except UnicodeDecodeError as exc:
        raise ValueError("os-release is not UTF-8") from exc
    parsed: dict[str, str] = {}
    for line in content.splitlines():
        item = line.strip()
        if not item or item.startswith("#"):
            continue
        if "=" not in item:
            raise ValueError("malformed os-release record")
        key, value = item.split("=", 1)
        if not _KEY.fullmatch(key) or key in parsed:
            raise ValueError("invalid or duplicate os-release key")
        if value.startswith(('"', "'")):
            if len(value) < 2 or value[-1] != value[0]:
                raise ValueError("unterminated os-release value")
            value = value[1:-1]
        if key in {"ID", "VERSION_ID"} and not _VALUE.fullmatch(value):
            raise ValueError("invalid OS identity")
        parsed[key] = value
    return parsed


def _installed(name: str, lookup: Callable[[str], str]) -> tuple[bool, str]:
    try:
        version = lookup(name)
    except importlib.metadata.PackageNotFoundError:
        return False, "missing"
    match = re.fullmatch(r"(\d+)\.(\d+)(?:\.\d+)?(?:[a-zA-Z0-9.+-]*)", version)
    if not match:
        return False, "unrecognized version"
    minimum, maximum = _REQUIRED[name]
    major, minor = int(match.group(1)), int(match.group(2))
    if name == "cryptography":
        accepted = minimum <= major < maximum
    else:
        accepted = major == 2 and minor >= 8
    return accepted, version


def inspect_environment(
    raw_os_release: bytes,
    python_version: tuple[int, int],
    package_lookup: Callable[[str], str],
    system_name: str = "Linux",
) -> dict[str, object]:
    """Return a deterministic, structured readiness decision; never mutate OS."""
    failures: list[str] = []
    try:
        release = parse_os_release(raw_os_release)
    except ValueError as exc:
        release = {}
        failures.append(str(exc))
    distro = release.get("ID", "unknown")
    distro_version = release.get("VERSION_ID", "unknown")
    if system_name != "Linux":
        failures.append("not Linux")
    if distro_version not in SUPPORTED.get(distro, frozenset()):
        failures.append("unsupported distribution/version")
    if not ((3, 10) <= python_version <= (3, 13)):
        failures.append("unsupported Python version")
    dependencies: dict[str, str] = {}
    for name in sorted(_REQUIRED):
        accepted, version = _installed(name, package_lookup)
        dependencies[name] = version
        if not accepted:
            failures.append(f"incompatible dependency: {name}")
    return {
        "ready": not failures,
        "distribution": distro,
        "distribution_version": distro_version,
        "python_version": ".".join(map(str, python_version)),
        "dependencies": dependencies,
        "issues": failures,
        "scope": "read_only_environment_preflight_not_full_homologation",
    }


def check_local(path: Path = Path("/etc/os-release")) -> dict[str, object]:
    """Inspect the local host, refusing symlinks and oversized input."""
    try:
        if path.is_symlink():
            approved = (path == Path("/etc/os-release")
                        and path.resolve() == Path("/usr/lib/os-release"))
            if not approved:
                raise ValueError("unsafe OS release path")
        if not path.is_file():
            raise ValueError("unsafe OS release path")
        with path.open("rb") as handle:
            data = handle.read(MAX_RELEASE_BYTES + 1)
    except (OSError, ValueError) as exc:
        return {"ready": False, "issues": [str(exc)],
                "scope": "read_only_environment_preflight_not_full_homologation"}
    return inspect_environment(
        data, sys.version_info[:2], importlib.metadata.version, platform.system()
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Read-only SG08 platform preflight")
    parser.parse_args(argv)
    result = check_local()
    print(json.dumps(result, sort_keys=True))
    return 0 if result["ready"] is True else 1


if __name__ == "__main__":
    raise SystemExit(main())
