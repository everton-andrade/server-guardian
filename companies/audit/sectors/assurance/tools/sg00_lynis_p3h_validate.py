"""Single host-side validation entry point."""
from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    env = dict(os.environ)
    env['PYTHONPATH'] = os.pathsep.join((str(root / 'tools'),
        str(root / 'sg-module00-controller-agent-v0.1'), env.get('PYTHONPATH', '')))
    check = subprocess.run([sys.executable, '-m', 'pytest', '-q',
                            str(root / 'tests/test_sg00_lynis_p3h.py')],
                           cwd=root, env=env, check=False)
    print('SG00_LYNIS_P3H=' + ('PASS' if check.returncode == 0 else 'FAIL')
          + ' staged=yes live_install=no')
    return 0 if check.returncode == 0 else 2


if __name__ == '__main__':
    raise SystemExit(main())
