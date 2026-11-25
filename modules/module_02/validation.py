"""Concise module-local validation, safe to run from the v0.3 project root.

Only known test commands are executed; no arbitrary input is dispatched.
"""

from __future__ import annotations

import argparse
import subprocess
import sys


def _run(name: str, argv: tuple[str, ...], timeout: int) -> bool:
    """Run one fixed test, showing only its outcome."""
    try:
        completed = subprocess.run(argv, stdout=subprocess.DEVNULL,
                                   stderr=subprocess.DEVNULL, check=False,
                                   timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as error:
        print(f"FAIL {name}: {type(error).__name__}")
        return False
    success = completed.returncode == 0
    print(f"{'PASS' if success else 'FAIL'} {name} (exit={completed.returncode})")
    return success


def main() -> int:
    parser = argparse.ArgumentParser(description="Concise Server Guardian validation")
    parser.add_argument("--vm", action="store_true",
                        help="run Ubuntu 22.04 acceptance checks on this machine")
    parser.add_argument("--full", action="store_true",
                        help="also run existing Module 00 p1-verify and audit")
    args = parser.parse_args()
    checks = [
        ("smoke", (sys.executable, "-m", "modules.module_02.quickcheck"), 30),
        ("pytest", (sys.executable, "-m", "pytest", "-q", "modules/module_02/tests"), 120),
    ]
    if args.full:
        checks.extend([
            ("p1-verify", ("./lab.sh", "p1-verify"), 240),
            ("audit", ("./lab.sh", "audit"), 240),
        ])
    if args.vm:
        checks.append(("vm-homologation",
                       (sys.executable, "-m", "modules.module_02.homologation"), 180))
    results = [_run(name, command, timeout) for name, command, timeout in checks]
    count = sum(results)
    status = "PASS" if count == len(results) else "FAIL"
    print(f"SG02_VALIDATION={status} passed={count}/{len(results)} "
          f"mode={'full' if args.full else 'quick'}{'-vm' if args.vm else ''}")
    return 0 if status == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
