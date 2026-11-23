#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
python3 -m unittest discover -s modules/module_03/tests -p 'test_*.py' -v
printf '%s\n' 'SG03_BLOCK02_PREFLIGHT=PASS planning_only=yes mutations=no'
