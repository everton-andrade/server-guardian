#!/usr/bin/env python3
"""Local SaaS CLI; customer isolation before any GUI or public service."""
import sys

if sys.version_info < (3, 10):
    raise SystemExit('Server Guardian requer Python 3.10 ou superior.')

from tools.saas.cli import main

if __name__ == '__main__':
    raise SystemExit(main())
