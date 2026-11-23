"""Fast and full regressions for SG02 increments 02.17–02.18."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--full", action="store_true")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    module00 = str(root / "sg-module00-controller-agent-v0.1")
    env = os.environ.copy()
    env["PYTHONPATH"] = os.pathsep.join(
        (module00, str(root), env.get("PYTHONPATH", ""))
    )
    commands = [
        ("smoke", [sys.executable, "-m", "modules.module_02.quickcheck"]),
        ("pytest", [sys.executable, "-m", "pytest", "-q",
                    "modules/module_02/tests"]),
    ]
    if args.full:
        commands.append((
            "m00_regression",
            [sys.executable, "-m", "modules.module_02.validation", "--full"],
        ))
    passed = 0
    for name, command in commands:
        try:
            result = subprocess.run(
                command, cwd=root, env=env, check=False,
                capture_output=True, text=True, timeout=240,
            )
            successful = result.returncode == 0
            if not successful:
                print((result.stdout + result.stderr)[-4000:])
        except (OSError, subprocess.TimeoutExpired) as error:
            successful = False
            print(f"FAIL {name} reason={type(error).__name__}")
        print(f"{'PASS' if successful else 'FAIL'} {name}")
        passed += successful
    status = "PASS" if passed == len(commands) else "FAIL"
    mode = "full" if args.full else "quick"
    print(f"SG02_FINAL_VALIDATION={status} passed={passed}/{len(commands)} "
          f"mode={mode} signed=no authorization_verified=no")
    return 0 if status == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
