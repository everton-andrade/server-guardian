"""Validate Lynis path regression without any privileged operation."""
from __future__ import annotations

from pathlib import Path
import os
import subprocess
import sys


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    environment = os.environ.copy()
    environment["PYTHONPATH"] = os.pathsep.join(
        (str(root / "tools"), str(root / "sg-module00-controller-agent-v0.1"))
    )
    command = [sys.executable, "-m", "pytest", "-q",
               "tests/test_sg00_lynis_paths.py"]
    result = subprocess.run(command, cwd=root, env=environment, check=False)
    state = "PASS" if result.returncode == 0 else "FAIL"
    print(f"SG00_LYNIS_P3I={state} executable=/usr/sbin/lynis live_audit=no")
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
