#!/usr/bin/env bash
# Explicit, lab-only SG02 deployment: no key or privilege changes.
set -Eeuo pipefail
trap 'code=$?; printf "SG02_INSTALL=FAIL line=%s exit=%s command=%q\n" "$LINENO" "$code" "$BASH_COMMAND" >&2' ERR
umask 077
[[ $(id -u) -eq 0 ]] || { echo 'Root required for installation' >&2; exit 2; }
source_dir=/vagrant
entry=/opt/server-guardian/p2_agent_entry.py
wrapper=/usr/local/libexec/sg00-agent-p1
venv=/opt/server-guardian/agent-venv/bin/python
state=/var/lib/server-guardian/agent-p1
[[ -f "$source_dir/tools/p2_agent_entry.py" && -f "$source_dir/sg-module00-controller-agent-v0.1/sg00/sg02_bridge.py" ]] || exit 2
[[ -f "$entry" && ! -L "$entry" && -f "$wrapper" && ! -L "$wrapper" ]] || exit 2
[[ "$(stat -c '%U:%G:%a' "$entry")" == 'root:root:644' ]] || exit 2
[[ "$(stat -c '%U:%G:%a' "$wrapper")" == 'root:root:755' ]] || exit 2
[[ -f "$state/private.key" && -f "$state/identity.json" ]] || exit 2
[[ "$(stat -c '%U:%G:%a' "$state")" == 'sgagent:sgagent:700' ]] || exit 2
# The Agent owns its signing key by design; it must be private, not unwritable.
[[ ! -L "$state/private.key" ]] || { echo 'SG02_INSTALL=FAIL private key is a symlink' >&2; exit 2; }
[[ "$(stat -c '%U:%G:%a' "$state/private.key")" == 'sgagent:sgagent:600' ]] || { echo 'SG02_INSTALL=FAIL private key ownership/mode unexpected' >&2; exit 2; }
[[ -x "$venv" ]] || exit 2
# Do not overwrite the installed SG00 package; extend it with one dedicated file.
sg02_module=$("$venv" - <<'PY'
from pathlib import Path
import sg00
print(Path(sg00.__file__).resolve().parent / 'sg02_bridge.py')
PY
)
[[ "$sg02_module" == /opt/server-guardian/agent-venv/lib/python*/site-packages/sg00/sg02_bridge.py ]] || { echo 'Unexpected module path' >&2; exit 2; }
[[ ! -L "$sg02_module" ]] || exit 2
install -o root -g root -m 0644 "$source_dir/sg-module00-controller-agent-v0.1/sg00/sg02_bridge.py" "$sg02_module"
install -o root -g root -m 0644 "$source_dir/tools/p2_agent_entry.py" "$entry"
"$venv" -m py_compile "$entry" "$sg02_module"
runuser -u sgagent -- "$venv" -c 'from sg00.sg02_bridge import verify_evidence; assert callable(verify_evidence)'
runuser -u sgagent -- test ! -w "$entry"
runuser -u sgagent -- test ! -w "$sg02_module"
# Verify the signer can READ its own protected key; never expose key contents.
runuser -u sgagent -- test -r "$state/private.key"
echo 'PASS: SG02 signed evidence operation installed; existing SSH wrapper and keys unchanged'
