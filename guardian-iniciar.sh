#!/usr/bin/env bash
set -eu
raiz=$(cd -- "$(dirname -- "$0")" && pwd)
exec python3 "$raiz/companies/platform/sectors/interface/primeiro_teste.py" "$@"
