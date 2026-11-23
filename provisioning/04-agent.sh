#!/usr/bin/env bash
# Lab-only: install the read-only Agent under the pre-existing vagrant account.
set -Eeuo pipefail
umask 027
readonly PACKAGE=/vagrant/sg-module00-controller-agent-v0.1
readonly ENV_DIR=/home/vagrant/.sg00-venv
[[ -f "$PACKAGE/pyproject.toml" ]] || { echo '[agent] Missing module package.' >&2; exit 1; }
command -v python3 >/dev/null || { echo '[agent] Python missing.' >&2; exit 1; }
if [[ ! -x "$ENV_DIR/bin/python" ]]; then
  runuser -u vagrant -- python3 -m venv "$ENV_DIR"
fi
runuser -u vagrant -- "$ENV_DIR/bin/python" -m pip install --disable-pip-version-check \
  "$PACKAGE"
runuser -u vagrant -- "$ENV_DIR/bin/python" -c 'import sg00.agent, server_guardian_core'
echo '[agent] PASS: isolated read-only Agent installed; enrollment is separate.'
