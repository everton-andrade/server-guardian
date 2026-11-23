"""Run P3G tests with the project's tool modules on sys.path."""
from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    env = os.environ.copy()
    existing = env.get('PYTHONPATH', '')
    paths = [str(ROOT / 'tools'), str(ROOT / 'sg-module00-controller-agent-v0.1')]
    if existing:
        paths.append(existing)
    env['PYTHONPATH'] = os.pathsep.join(paths)
    result = subprocess.run(
        [sys.executable, '-m', 'pytest', '-q',
         str(ROOT / 'tests/test_sg00_lynis_p3g.py'),
         str(ROOT / 'tests/test_sg00_lynis_broker_receipts.py')],
        cwd=ROOT,
        env=env,
        check=False,
    )
    status = 'PASS' if result.returncode == 0 else 'FAIL'
    print('SG00_LYNIS_P3G=' + status +
          ' signed_gate=existing apt_backend=staged artifacts=staged live_install=no',
          flush=True)
    return 0 if result.returncode == 0 else 2


if __name__ == '__main__':
    sys.exit(main())
