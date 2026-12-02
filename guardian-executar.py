#!/usr/bin/env python3
"""Apply maintained hardening controls step by step, by blocks, or as a complete selection."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'sg-module00-controller-agent-v0.1')]
from execution_campaign import main
if __name__ == '__main__':
    raise SystemExit(main())
