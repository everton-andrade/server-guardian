#!/bin/bash
set -euo pipefail
src=$(cd "$(dirname "$0")/.." && pwd)
python3 -m venv "$src/.controller-venv"
"$src/.controller-venv/bin/pip" install "$src/sg-module00-controller-agent-v0.1"
"$src/.controller-venv/bin/python" "$src/guardian-ops.py" --help
printf '%s\n' 'Controller preparado. Use .controller-venv/bin/python guardian-ops.py. Nenhuma identidade SSH foi aceita automaticamente.'
