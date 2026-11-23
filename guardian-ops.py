#!/usr/bin/env python3
"""Unified entry point for an enrolled Guardian installation."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "sg-module00-controller-agent-v0.1")]
from operator_flow import main

if __name__ == "__main__":
    raise SystemExit(main())
