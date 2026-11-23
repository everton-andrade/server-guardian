"""Run SG00↔SG02 offline contract acceptance and print machine-readable result."""
import sys
from pathlib import Path


def main() -> int:
    try:
        import pytest
    except ImportError:
        print('SG00_SG02=FAIL reason=pytest_missing')
        return 2
    target = Path(__file__).resolve().parents[1] / 'tests' / 'test_sg00_sg02_bridge.py'
    code = pytest.main(['-q', str(target)])
    print('SG00_SG02=PASS' if code == 0 else 'SG00_SG02=FAIL')
    return int(code)


if __name__ == '__main__':
    sys.exit(main())
