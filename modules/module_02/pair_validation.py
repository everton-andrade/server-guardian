"""One-command verification for the paired SG02 increments 02.15 and 02.16."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path


def main() -> int:
    root = Path(__file__).resolve().parents[2]
    commands = (
        ("pytest", [sys.executable, "-m", "pytest", "-q", "modules/module_02/tests"]),
        ("full", [sys.executable, "-m", "modules.module_02.validation", "--full"]),
    )
    passed = 0
    for name, args in commands:
        try:
            completed = subprocess.run(
                args, cwd=root, check=False, timeout=180,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
            )
            success = completed.returncode == 0
            if not success:
                print(completed.stdout[-4000:])
        except (OSError, subprocess.TimeoutExpired) as error:
            print(f"FAIL {name} reason={type(error).__name__}")
            success = False
        print(f"{'PASS' if success else 'FAIL'} {name}")
        passed += success
    result = "PASS" if passed == len(commands) else "FAIL"
    print(f"SG02_PAIR={result} passed={passed}/{len(commands)} "
          "m00_audit_verification=available sg02_signed=no")
    return 0 if result == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
