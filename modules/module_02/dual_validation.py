"""Compare two independent, read-only /etc access checks on the Vagrant VM.

This is a coverage comparison, not a file-diff or signed audit attestation.
"""

from __future__ import annotations

import argparse
import re
import subprocess
from dataclasses import dataclass
from typing import Callable

COUNTER_NAMES = (
    "unchanged", "modified", "created", "removed", "indeterminate",
    "inaccessible_before", "inaccessible_after", "walk_errors_before",
    "walk_errors_after",
)
LINE_RE = re.compile(r"^SG02_ACCESS=(PASS|PARTIAL|DRIFT) mode=(standard|privileged) (.*)$")
MAX_OUTPUT = 16384
RUN_TIMEOUT = 240


@dataclass(frozen=True)
class AccessResult:
    """One parsed outcome from the existing access_validation interface."""

    status: str
    mode: str
    counters: dict[str, int]


def parse_result(output: str, expected_mode: str) -> AccessResult:
    """Reject malformed, duplicated or contradictory final summaries."""
    if expected_mode not in {"standard", "privileged"}:
        raise ValueError("Unknown mode")
    if len(output) > MAX_OUTPUT:
        raise ValueError("Output limit exceeded")
    lines = [line for line in output.splitlines() if line.startswith("SG02_ACCESS=")]
    if len(lines) != 1:
        raise ValueError("Expected exactly one SG02_ACCESS line")
    match = LINE_RE.fullmatch(lines[0])
    if match is None or match.group(2) != expected_mode:
        raise ValueError("Invalid mode or status")
    pairs = match.group(3).split()
    if len(pairs) != len(COUNTER_NAMES):
        raise ValueError("Invalid counter count")
    counters: dict[str, int] = {}
    for item in pairs:
        key, separator, value = item.partition("=")
        if not separator or key not in COUNTER_NAMES or key in counters:
            raise ValueError("Invalid counter name")
        if not value.isascii() or not value.isdecimal():
            raise ValueError("Invalid counter value")
        counters[key] = int(value)
        if counters[key] > 10_000_000:
            raise ValueError("Counter exceeds safe limit")
    if set(counters) != set(COUNTER_NAMES):
        raise ValueError("Missing counters")
    status = match.group(1)
    if status == "PASS" and any(counters[name] for name in (
        "modified", "created", "removed", "indeterminate",
        "inaccessible_before", "inaccessible_after", "walk_errors_before",
        "walk_errors_after",
    )):
        raise ValueError("PASS is inconsistent with counters")
    return AccessResult(status=status, mode=expected_mode, counters=counters)


def summarize(standard: AccessResult, privileged: AccessResult) -> str:
    """Summarize coverage without claiming source attribution or zero drift."""
    if standard.mode != "standard" or privileged.mode != "privileged":
        raise ValueError("Incorrect result mode")
    if privileged.status == "PASS":
        coverage = "PASS"
    elif privileged.status == "DRIFT":
        coverage = "DRIFT"
    else:
        coverage = "PARTIAL"
    return (
        f"SG02_DUAL={coverage} standard={standard.status} "
        f"privileged={privileged.status} "
        f"standard_unchanged={standard.counters['unchanged']} "
        f"privileged_unchanged={privileged.counters['unchanged']} "
        f"standard_indeterminate={standard.counters['indeterminate']} "
        f"privileged_indeterminate={privileged.counters['indeterminate']} "
        "signed=no"
    )


def run_check(
    mode: str,
    runner: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run,
) -> AccessResult:
    """Use fixed Vagrant arguments and require expected exit code semantics."""
    if mode not in {"standard", "privileged"}:
        raise ValueError("Unknown mode")
    prefix = "sudo -n " if mode == "privileged" else ""
    command = (
        "cd /vagrant && " + prefix
        + "python3 -m modules.module_02.access_validation --mode " + mode
    )
    proc = runner(
        ["vagrant", "ssh", "-c", command],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        check=False,
        timeout=RUN_TIMEOUT,
    )
    if len(proc.stdout) > MAX_OUTPUT or len(proc.stderr) > MAX_OUTPUT:
        raise ValueError("Output limit exceeded")
    result = parse_result(proc.stdout, mode)
    expected = 0 if result.status == "PASS" else 3
    if proc.returncode != expected:
        raise ValueError("Exit status does not match result")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="Compare /etc coverage at two privilege levels")
    parser.parse_args()
    try:
        standard = run_check("standard")
        privileged = run_check("privileged")
        print(summarize(standard, privileged))
        return 0 if privileged.status == "PASS" else 3
    except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
        print(f"SG02_DUAL=FAIL reason={type(exc).__name__}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
