"""Local P3B acceptance. Does not touch a VM or install packages."""
from __future__ import annotations

import subprocess
import sys


def main() -> int:
    result = subprocess.run(
        [sys.executable, '-m', 'pytest', '-q',
         'tests/test_sg00_lynis_backend.py'], check=False,
    )
    if result.returncode:
        print('SG00_LYNIS_P3B=FAIL')
        return 1
    print('SG00_LYNIS_P3B=PASS backend_only=yes live_authorization=no')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
