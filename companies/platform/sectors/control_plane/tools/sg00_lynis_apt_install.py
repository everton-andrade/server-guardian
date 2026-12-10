"""Allowlisted root-broker Lynis installation with conservative APT preflight.

Only for invocation after authenticated socket peer + signed, nonce-spent M00
authorization. No network repository modifications or shell commands.
"""
from __future__ import annotations

from dataclasses import dataclass
import re
import subprocess
from typing import Callable

from sg00_lynis_inspection import os_release, inspect_lynis
from sg00_lynis_provenance import ProvenanceDenied, verify_candidate


class InstallRejected(ValueError):
    """APT preflight or installation failed closed."""


@dataclass(frozen=True)
class CommandResult:
    code: int | None
    output: str
    timed_out: bool = False
    error: str | None = None


Command = Callable[[tuple[str, ...], int], CommandResult]


def _diagnostic_tail(output: str, limit: int = 2048) -> str:
    """Bounded printable APT diagnostic, safe for a signed JSON receipt."""
    if not isinstance(output, str):
        return ""
    printable = "".join(char if char == "\n" or " " <= char <= "~" else "?" for char in output)
    return printable[-limit:]


def command(argv: tuple[str, ...], timeout: int) -> CommandResult:
    """Bounded fixed-argv subprocess; never invoke shell or inherit locale."""
    try:
        result = subprocess.run(
            argv, shell=False, check=False, stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            env={"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LANG": "C", "LC_ALL": "C", "DEBIAN_FRONTEND": "noninteractive"},
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return CommandResult(None, "", timed_out=True, error="timeout")
    except OSError as exc:
        return CommandResult(None, "", error=type(exc).__name__)
    if len(result.stdout) > 256 * 1024:
        return CommandResult(result.returncode, "", error="output_limit")
    return CommandResult(result.returncode, result.stdout.decode("utf-8", "replace"))


def _successful(result: CommandResult, label: str) -> str:
    if result.code != 0 or result.timed_out or result.error:
        raise InstallRejected(f"{label} failed: {result.error or result.code}")
    return result.output


def _packages(simulation: str) -> tuple[str, ...]:
    """Reject simulation if apt would remove/upgrade or lacks clear installs."""
    if not isinstance(simulation, str) or len(simulation) > 256 * 1024:
        raise InstallRejected("Invalid simulation")
    result: list[str] = []
    for line in simulation.splitlines():
        if re.match(r"^(Remv|Purg|Upg|Inst)\s", line):
            match = re.match(r"^Inst ([a-z0-9][a-z0-9+.-]*)\s", line)
            if not match:
                raise InstallRejected("APT simulation changes outside allowed installation")
            result.append(match.group(1))
    if "lynis" not in result or len(result) != len(set(result)) or len(result) > 32:
        raise InstallRejected("Unexpected APT installation plan")
    return tuple(result)


def preflight(runner: Command = command) -> dict[str, object]:
    """Check every planned package's selected APT source against distro allowlist.

    APT still verifies repository Release signatures during actual download;
    this parser alone is NOT a cryptographic provenance claim.
    """
    release = os_release(__import__("pathlib").Path("/etc/os-release"))
    distro = release["distribution"]
    known = {('ubuntu', '22.04'): 'jammy',
             ('ubuntu', '24.04'): 'noble',
             ('debian', '12'): 'bookworm',
             ('debian', '13'): 'trixie'}
    codename = known.get((distro, release.get('version')))
    if codename is None:
        raise InstallRejected('Unsupported distro release')
    simulate = ("/usr/bin/apt-get", "-s", "--no-install-recommends", "--no-remove", "--no-upgrade", "install", "--", "lynis")
    planned = _packages(_successful(runner(simulate, 40), "APT simulation"))
    global_policy = _successful(
        runner(("/usr/bin/apt-cache", "policy"), 10), "Global APT policy"
    )
    versions = {}
    for package in planned:
        policy = _successful(runner(("/usr/bin/apt-cache", "policy", package), 10), "APT policy")
        try:
            candidate = verify_candidate(
                policy, distro, codename, global_policy=global_policy
            )
        except ProvenanceDenied as exc:
            raise InstallRejected(f"Unapproved APT source for {package}") from exc
        versions[package] = candidate.version
    return {"packages": list(planned), "versions": versions,
            "distribution": distro, "codename": codename,
            "source_metadata_verified": True,
            "repository_signature_checked_by_apt_on_install": True}


def install_lynis(
    *, runner: Command = command,
    inspector: Callable[[], dict[str, object]] = inspect_lynis,
    plan: Callable[[Command], dict[str, object]] = preflight,
) -> dict[str, object]:
    """Install only Lynis and necessary approved dependencies, fail closed."""
    before = inspector()
    if before.get("installed") is True and before.get("functional") is True:
        return {"schema": "sg00.lynis-install.v1", "status": "already_installed",
                "installed": True, "functional": True, "changed": False,
                "version": before.get("lynis_version")}
    selection = plan(runner)
    if not selection.get("source_metadata_verified"):
        raise InstallRejected("Unverified APT metadata")
    version = selection.get('versions', {}).get('lynis')
    if type(version) is not str or not re.fullmatch(r'[0-9][0-9A-Za-z.+:~\-]*', version):
        raise InstallRejected('Missing approved Lynis version')
    argv = ("/usr/bin/apt-get", "-o", "APT::Get::AllowUnauthenticated=false",
            "-y", "--no-install-recommends", "--no-remove", "--no-upgrade",
            "install", "--", "lynis=" + version)
    result = runner(argv, 600)
    if result.code != 0 or result.timed_out or result.error:
        return {"schema": "sg00.lynis-install.v1", "status": "failed",
                "changed": "unknown", "returncode": result.code,
                "timed_out": result.timed_out, "error": result.error or "apt_exit_nonzero",
                "apt_output_tail": _diagnostic_tail(result.output),
                "plan": selection}
    after = inspector()
    if after.get("installed") is not True or after.get("functional") is not True:
        raise InstallRejected("APT completed but Lynis did not pass functional verification")
    return {"schema": "sg00.lynis-install.v1", "status": "installed",
            "changed": True, "installed": True, "functional": True,
            "version": after.get("lynis_version"), "returncode": result.code,
            "plan": selection}
