"""Read-only Lynis discovery; never implies privileged broker authorization.

This is a staging module: it is NOT a network endpoint or the M07 port.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
import os
import stat
import subprocess
from typing import Callable

MAX_OUTPUT = 16384
VERSION_LINE = re.compile(r"(?im)^\s*(?:version\s*[:=]\s*)?(\d+\.\d+(?:\.\d+)?)\s*$")


@dataclass(frozen=True)
class CommandObservation:
    returncode: int | None
    stdout: str
    stderr: str
    timed_out: bool
    error: str | None


Runner = Callable[[list[str], int], CommandObservation]


def run_fixed(argv: list[str], timeout: int) -> CommandObservation:
    """Run a developer-controlled command with bounded output and timeout."""
    try:
        completed = subprocess.run(
            argv, check=False, stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            timeout=timeout, shell=False,
        )
    except subprocess.TimeoutExpired:
        return CommandObservation(None, "", "", True, "timeout")
    except OSError as exc:
        return CommandObservation(None, "", "", False, type(exc).__name__)
    if len(completed.stdout) > MAX_OUTPUT or len(completed.stderr) > MAX_OUTPUT:
        return CommandObservation(completed.returncode, "", "", False, "output_limit")
    return CommandObservation(
        completed.returncode,
        completed.stdout.decode("utf-8", errors="replace"),
        completed.stderr.decode("utf-8", errors="replace"),
        False, None,
    )


def os_release(
    path: Path,
    *,
    trusted_link_target: Path = Path("/usr/lib/os-release"),
) -> dict[str, str]:
    """Read /etc/os-release, permitting only its standard trusted symlink.

    Never traverse a caller-selected symlink. On a real host, the linked
    file must be a root-owned, non-writable regular file. A no-follow open
    prevents a last-component symlink substitution during the read.
    """
    try:
        is_link = path.is_symlink()
        if is_link:
            # Debian/Ubuntu commonly use /etc/os-release -> /usr/lib/os-release.
            if (not trusted_link_target.is_absolute()
                    or trusted_link_target.is_symlink()
                    or path.resolve(strict=True) != trusted_link_target):
                raise ValueError("Untrusted os-release symlink")
            read_path = trusted_link_target
        else:
            read_path = path
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(read_path, flags)
        try:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_size > 16384:
                raise ValueError("Invalid os-release file")
            if path == Path("/etc/os-release"):
                if info.st_uid != 0 or stat.S_IMODE(info.st_mode) & 0o022:
                    raise ValueError("Unsafe os-release ownership or mode")
                if is_link and path.lstat().st_uid != 0:
                    raise ValueError("Untrusted os-release link owner")
            raw = os.read(fd, 16385)
            if len(raw) > 16384:
                raise ValueError("Oversized os-release file")
        finally:
            os.close(fd)
        content = raw.decode("utf-8")
    except (OSError, UnicodeError) as exc:
        raise ValueError("Cannot read os-release") from exc
    fields: dict[str, str] = {}
    for line in content.splitlines():
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        if key not in {"ID", "VERSION_ID"}:
            continue
        value = value.strip().strip('"').strip("'")
        if key in fields or not re.fullmatch(r"[a-z0-9.]+", value):
            raise ValueError("Ambiguous os-release value")
        fields[key] = value
    if fields.get("ID") not in {"ubuntu", "debian"} or not fields.get("VERSION_ID"):
        raise ValueError("Unsupported distribution")
    return {"distribution": fields["ID"], "version": fields["VERSION_ID"]}


def _version(observation: CommandObservation) -> str | None:
    if observation.returncode != 0 or observation.error or observation.timed_out:
        return None
    match = VERSION_LINE.search(observation.stdout)
    return match.group(1) if match else None


def inspect_lynis(
    runner: Runner = run_fixed,
    release_path: Path = Path("/etc/os-release"),
) -> dict[str, object]:
    """Collect installation metadata without changing the system.

    Package origin is explicitly UNVERIFIED: apt-cache policy or package
    name alone cannot establish repository provenance. This blocks install.
    """
    release = os_release(release_path)
    package = runner(["/usr/bin/dpkg-query", "-W", "-f=${Status}\\n${Version}\\n", "lynis"], 8)
    installed = package.returncode == 0 and not package.error and (
        package.stdout.splitlines()[:1] == ["install ok installed"]
    )
    package_version = package.stdout.splitlines()[1] if installed and len(package.stdout.splitlines()) > 1 else None
    executable = runner(["/usr/sbin/lynis", "show", "version"], 12) if installed else None
    active_version = _version(executable) if executable is not None else None
    functional = active_version is not None
    return {
        "schema": "sg00.lynis-inspection.v1",
        **release,
        "installed": installed,
        "package_version": package_version,
        "functional": functional,
        "lynis_version": active_version,
        "origin_verified": False,
        "installation_allowed": False,
        "reason": "official_repository_provenance_not_yet_verified",
        "package_error": package.error if package.error else (
            "timeout" if package.timed_out else None
        ),
        "version_error": (
            None if executable is None or functional else
            executable.error or ("timeout" if executable.timed_out else "invalid_version")
        ),
    }
