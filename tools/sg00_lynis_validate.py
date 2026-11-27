"""Local contract tests; does not access Vagrant or install Lynis."""
from pathlib import Path
import subprocess
import sys


def main() -> int:
    test = Path(__file__).resolve().parents[1] / "tests" / "test_sg00_lynis_contract.py"
    result = subprocess.run([sys.executable, "-m", "pytest", "-q", str(test)], check=False)
    print("SG00_LYNIS_CONTRACT=" + ("PASS" if result.returncode == 0 else "FAIL"))
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
