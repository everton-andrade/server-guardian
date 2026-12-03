#!/bin/bash
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
python3 tools/package_release.py
unzip -tq dist/server-guardian.zip
(cd dist && sha256sum -c SHA256SUMS)
