#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
PYTHON="${PWD}/.controller-venv/bin/python"
if [[ ! -x "$PYTHON" ]]; then
  echo 'Execute ./lab.sh up antes dos testes.' >&2
  exit 2
fi
"$PYTHON" -m pip install --disable-pip-version-check 'pytest>=8,<10'
"$PYTHON" -m pytest -v sg-module00-controller-agent-v0.1/tests
