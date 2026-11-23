"""Single host validation entrypoint for staged SG00 Lynis P3E/P3F."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", str(root / "tests" / "test_sg00_lynis_p3ef.py")],
        check=False,
    )
    if proc.returncode:
        print("SG00_LYNIS_P3EF=FAIL")
        return 2
    print("SG00_LYNIS_P3EF=PASS provenance=staged chunks=staged live_install=no signed_transport=no")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
