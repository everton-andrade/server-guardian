"""Final Ubuntu 22.04 SG02 release gate; no target-system changes.

Run on the Vagrant controller host from the v0.3 checkout. All commands are
fixed. A release is not accepted without real privileged coverage and the
customer report's reconstruction/verification inside the VM.
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

ROOT = Path(__file__).resolve().parents[2]
MODULE00 = ROOT / "sg-module00-controller-agent-v0.1"
MAX_CAPTURE = 128 * 1024
REPORT_LINE = re.compile(
    r"^SG02_FINAL_REPORT=PASS coverage=(PASS|PARTIAL|DRIFT) "
    r"undeclared=([0-9]+) authorized=no signed=no$"
)
DUAL_LINE = re.compile(
    r"^SG02_DUAL=(PASS|PARTIAL|DRIFT) standard=(PASS|PARTIAL|DRIFT) "
    r"privileged=(PASS|PARTIAL|DRIFT) .* signed=no$"
)
TEST_LINE = re.compile(
    r"^SG02_FINAL_VALIDATION=PASS passed=3/3 mode=full "
    r"signed=no authorization_verified=no$"
)


@dataclass(frozen=True)
class Check:
    """An immutable fixed command and its expected terminal output."""

    name: str
    argv: tuple[str, ...]
    pattern: re.Pattern[str]
    timeout: int


def _remote_report() -> str:
    """Use fixed paths: no user-controlled shell fragments or arbitrary commands."""
    base = "/home/vagrant/sg02-evidence/"
    return (
        "cd /vagrant && sudo -n python3 -m modules.module_02.client_final "
        "verify --before " + base + "before.json --after " + base
        + "after.json --evidence " + base + "evidence.json --declaration "
        + base + "declaration.json --output " + base + "client-final.md"
    )


def checks() -> tuple[Check, ...]:
    """Build the ordered, non-customizable release checks."""
    return (
        Check(
            "regression",
            (sys.executable, "-m", "modules.module_02.final_validation", "--full"),
            TEST_LINE,
            600,
        ),
        Check(
            "dual_access",
            (sys.executable, "-m", "modules.module_02.dual_validation"),
            DUAL_LINE,
            600,
        ),
        Check(
            "real_report",
            ("vagrant", "ssh", "-c", _remote_report()),
            REPORT_LINE,
            180,
        ),
    )


def _environment() -> dict[str, str]:
    env = os.environ.copy()
    env["PYTHONPATH"] = os.pathsep.join(
        (str(MODULE00), str(ROOT), env.get("PYTHONPATH", ""))
    )
    return env


def parse_terminal(output: str, pattern: re.Pattern[str]) -> re.Match[str]:
    """Require exactly one valid summary; reject mixed or duplicated output."""
    if len(output.encode("utf-8")) > MAX_CAPTURE:
        raise ValueError("Output exceeds limit")
    expected_prefix = pattern.pattern.split("=")[0].lstrip("^" ) + "="
    lines = [line for line in output.splitlines() if line.startswith(expected_prefix)]
    if len(lines) != 1:
        raise ValueError("Missing or duplicated terminal summary")
    match = pattern.fullmatch(lines[0])
    if match is None:
        raise ValueError("Unexpected terminal summary")
    return match


def run_check(
    check: Check,
    runner: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run,
) -> tuple[bool, str]:
    """Check process status and semantic outcome, not a PASS substring alone."""
    try:
        completed = runner(
            list(check.argv), cwd=ROOT, env=_environment(),
            capture_output=True, text=True, check=False, timeout=check.timeout,
        )
        if completed.returncode != 0:
            return False, f"exit_{completed.returncode}"
        match = parse_terminal(completed.stdout, check.pattern)
        if check.name == "dual_access":
            if match.group(1) != "PASS" or match.group(3) != "PASS":
                return False, "coverage_incomplete"
        if check.name == "real_report":
            if match.group(1) != "PASS":
                return False, "coverage_incomplete"
            if int(match.group(2)) != 0:
                return False, "undeclared_changes"
        return True, "ok"
    except (OSError, ValueError, UnicodeError, subprocess.TimeoutExpired) as error:
        return False, type(error).__name__


def evaluate(
    configured: tuple[Check, ...],
    runner: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run,
) -> tuple[int, int]:
    """Continue all checks after a failure; avoid silent or skipped checks."""
    passed = 0
    for check in configured:
        ok, reason = run_check(check, runner)
        passed += int(ok)
        print(f"{'PASS' if ok else 'FAIL'} {check.name} reason={reason}")
    return passed, len(configured)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--signed", action="store_true")
    for name in ("before", "after", "evidence", "declaration", "output",
                 "signed-envelope", "signed-context"):
        parser.add_argument("--" + name, type=Path)
    args = parser.parse_args()
    passed, total = evaluate(checks())
    signed = False
    if args.signed:
        required = (args.before, args.after, args.evidence,
                    args.declaration, args.output, args.signed_envelope)
        if all(required):
            command = (
                sys.executable, "-m", "modules.module_02.client_final",
                "verify-signed", "--before", str(args.before), "--after",
                str(args.after), "--evidence", str(args.evidence),
                "--declaration", str(args.declaration), "--output",
                str(args.output), "--signed-envelope", str(args.signed_envelope),
            )
            if args.signed_context is not None:
                command += ("--signed-context", str(args.signed_context))
            check = Check(
                "signed_evidence", command,
                re.compile(r"^SG02_SIGNED_REPORT=PASS signed=yes authorization_verified=no$"),
                120,
            )
            signed, reason = run_check(check)
        else:
            reason = "missing_signed_artifacts"
        passed += int(signed)
        total += 1
        print(f"{'PASS' if signed else 'FAIL'} signed_evidence reason={reason}")
    status = "PASS" if passed == total else "FAIL"
    print(
        f"SG02_RELEASE={status} passed={passed}/{total} "
        f"os=ubuntu22.04 signed={'yes' if signed else 'no'} authorization_verified=no"
    )
    return 0 if status == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
