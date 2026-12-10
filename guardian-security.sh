#!/usr/bin/env bash
# Local only; no downloads, package installation, cloud scans or auto-apply.
set -euo pipefail
root=$(cd "$(dirname "$0")" && pwd)
python=${GUARDIAN_PYTHON:-python3}
if ! command -v "$python" >/dev/null 2>&1; then
  echo 'Python não encontrado. Use o ambiente de instalação do Server Guardian.' >&2
  exit 1
fi
if [[ $# == 0 ]]; then
  echo 'Somente diagnóstico. Serão criados relatórios locais privados; nenhuma configuração será alterada.'
  exec "$python" "$root/guardian-security.py" audit --output "${HOME:?}/guardian-seguranca-$(date -u +%Y%m%dT%H%M%S)-$$"
fi
exec "$python" "$root/guardian-security.py" "$@"
