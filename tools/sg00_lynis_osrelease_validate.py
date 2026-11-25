"""Single host command for P3D os-release fix regression."""
from __future__ import annotations

import subprocess
import sys


def main() -> int:
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-q",
         "tests/test_sg00_lynis_osrelease_fix.py"],
        check=False,
    )
    if proc.returncode:
        print("SG00_LYNIS_OSRELEASE=FAIL")
        return 1
    print("SG00_LYNIS_OSRELEASE=PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
