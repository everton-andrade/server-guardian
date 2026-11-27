"""Single host-side local contract verification command."""
from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys


def main() -> int:
    root = Path(__file__).resolve().parent.parent
    env = dict(os.environ)
    env["PYTHONPATH"] = str(root / "tools") + os.pathsep + env.get("PYTHONPATH", "")
    cmd = [sys.executable, "-m", "pytest", "-q",
           str(root / "tests/test_p2_execution_receipts.py")]
    result = subprocess.run(cmd, cwd=root, env=env, check=False)
    print(f"SG00_P2_RECEIPTS={'PASS' if result.returncode == 0 else 'FAIL'}",
          flush=True)
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
