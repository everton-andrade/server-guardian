"""M00 APT failure diagnostic check. No VM operations or installations."""
from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join(
        (str(root / "tools"), str(root / "sg-module00-controller-agent-v0.1"), env.get("PYTHONPATH", ""))
    )
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "tests/test_sg00_lynis_apt_output.py",
         "tests/test_sg00_lynis_p3g.py", "-k", "not preflight"],
        cwd=root, env=env, check=False,
    )
    status = "PASS" if result.returncode == 0 else "FAIL"
    print(f"SG00_LYNIS_APT_OUTPUT={status} test_only=yes")
    return 0 if result.returncode == 0 else 2


if __name__ == "__main__":
    sys.exit(main())
