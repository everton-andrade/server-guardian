#!/bin/bash
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
mkdir -p dist
git archive --format=zip --prefix=server-guardian/ HEAD > dist/server-guardian.zip
python3 - <<'PYMANIFEST'
import hashlib,json,zipfile
from tools.release_install import SCHEMA
with zipfile.ZipFile('dist/server-guardian.zip','a',zipfile.ZIP_DEFLATED) as archive:
    files={name.removeprefix('server-guardian/'):hashlib.sha256(archive.read(name)).hexdigest()
           for name in archive.namelist() if not name.endswith('/')}
    archive.writestr('server-guardian/release-manifest.json',json.dumps(dict(schema_version=1,state_contract=SCHEMA,files=files),sort_keys=True))
PYMANIFEST
unzip -tq dist/server-guardian.zip
(cd dist && sha256sum server-guardian.zip > SHA256SUMS)
