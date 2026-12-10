#!/usr/bin/env bash
# Root-only signed gateway for the existing P2 fixture broker.
set -Eeuo pipefail
umask 077
[[ $(id -u) -eq 0 ]] || exit 2
runtime=/opt/server-guardian/p2-broker
state=/var/lib/server-guardian/p2-broker-lab
source=/vagrant/tools
controller=/opt/server-guardian/controller-public.json
agent=/var/lib/server-guardian/agent-p1/identity.json
for name in p2_signed_policy.py p2_signed_gateway.py; do
  [[ -f "$source/$name" && ! -L "$source/$name" ]] || exit 2
done
[[ -d "$runtime" && ! -L "$runtime" ]] || exit 2
[[ "$(stat -c '%U:%G:%a' "$runtime")" == root:root:700 ]] || exit 2
[[ "$(stat -c '%U:%G:%a' "$state")" == root:root:700 ]] || exit 2
[[ -f "$controller" && ! -L "$controller" ]] || exit 2
[[ -f "$agent" && ! -L "$agent" ]] || exit 2
# Use the installed, root-controlled policy. Never overwrite it on subsequent runs.
if [[ ! -e "$state/p2-policy.json" ]]; then
  /opt/server-guardian/agent-venv/bin/python - "$controller" "$agent" "$state/p2-policy.json" <<'PY'
import json
import os
import sys
from pathlib import Path
from sg00.identity import read_public
controller = read_public(Path(sys.argv[1]), 'controller')
agent = read_public(Path(sys.argv[2]), 'agent')
policy = {'controller_id': controller['id'],
          'controller_public_key': controller['public_key'],
          'server_id': agent['id']}
fd = os.open(sys.argv[3], os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
with os.fdopen(fd, 'w', encoding='utf-8') as output:
    json.dump(policy, output, sort_keys=True)
    output.flush()
    os.fsync(output.fileno())
PY
fi
[[ "$(stat -c '%U:%G:%a' "$state/p2-policy.json")" == root:root:600 ]] || exit 2
for name in p2_signed_policy.py p2_signed_gateway.py; do
  install -o root -g root -m 0600 "$source/$name" "$runtime/$name"
done
runuser -u sgagent -- test ! -r "$runtime/p2_signed_gateway.py"
runuser -u sgagent -- test ! -r "$state/p2-policy.json"
echo 'PASS: root-only P2 signed policy installed; no Agent privilege granted'
