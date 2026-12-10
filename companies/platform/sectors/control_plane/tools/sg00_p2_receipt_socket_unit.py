"""One-command host unit test gate."""
from __future__ import annotations

from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "tests/test_p2_receipt_socket_integration.py"],
        cwd=ROOT, check=False,
    )
    print(f"SG00_P2_RECEIPT_SOCKET_UNIT={'PASS' if result.returncode == 0 else 'FAIL'}")
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
