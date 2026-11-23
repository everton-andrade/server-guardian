"""Local SG03 read-only contract validation; never modifies sysctls."""
from __future__ import annotations

from pathlib import Path
import subprocess
import os
import sys

ROOT = Path(__file__).resolve().parents[1]
TEST = ROOT / 'tests' / 'test_sg00_sysctl_read.py'


def main() -> int:
    env = os.environ.copy()
    paths = [str(ROOT / 'tools'),
             str(ROOT / 'sg-module00-controller-agent-v0.1')]
    previous = env.get('PYTHONPATH')
    env['PYTHONPATH'] = os.pathsep.join(paths + ([previous] if previous else []))
    result = subprocess.run([sys.executable, '-m', 'pytest', '-q', str(TEST)],
                            check=False, env=env)
    if result.returncode:
        print('SG03_SYSCTL_READ_V1=FAIL staged=yes live=no')
        return result.returncode
    print('SG03_SYSCTL_READ_V1=PASS staged=yes live=no')
    return 0


if __name__ == '__main__':
    sys.exit(main())
