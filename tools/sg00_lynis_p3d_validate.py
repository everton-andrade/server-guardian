"""Unit-only P3D gate, intentionally does not install anything."""
from __future__ import annotations

import subprocess
import sys


def main() -> int:
    result = subprocess.run(
        [sys.executable, '-m', 'pytest', '-q', 'tests/test_sg00_lynis_p3d.py'],
        check=False,
    )
    if result.returncode:
        print('SG00_LYNIS_P3D=FAIL')
        return 1
    print('SG00_LYNIS_P3D=PASS socket_route=staged installation=no artifacts_transport=no')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
