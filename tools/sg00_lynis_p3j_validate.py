"""Host-side check for SG00 Lynis evidence permissions regression."""
from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    environment = os.environ.copy()
    environment['PYTHONPATH'] = os.pathsep.join((
        str(root / 'tools'), str(root / 'sg-module00-controller-agent-v0.1'),
    ))
    result = subprocess.run(
        [sys.executable, '-m', 'pytest', '-q',
         'tests/test_sg00_lynis_p3j.py', 'tests/test_sg00_lynis_paths.py'],
        cwd=root, env=environment, check=False,
    )
    state = 'PASS' if result.returncode == 0 else 'FAIL'
    print(f'SG00_LYNIS_P3J={state} evidence_permissions=0600 remote=untested')
    return result.returncode


if __name__ == '__main__':
    raise SystemExit(main())
