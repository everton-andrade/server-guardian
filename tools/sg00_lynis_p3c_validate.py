"""One-command validation for the signed Lynis intent gate."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path


def main() -> int:
    root = Path(__file__).resolve().parent.parent
    env = dict(os.environ)
    env['PYTHONPATH'] = os.pathsep.join((str(root / 'tools'), env.get('PYTHONPATH', '')))
    completed = subprocess.run(
        [sys.executable, '-m', 'pytest', '-q', str(root / 'tests' / 'test_sg00_lynis_signed_policy.py')],
        cwd=root, env=env, check=False,
    )
    status = 'PASS' if completed.returncode == 0 else 'FAIL'
    print(f'SG00_LYNIS_P3C={status} signed_gate=yes broker_runtime=no')
    return completed.returncode


if __name__ == '__main__':
    raise SystemExit(main())
