#!/usr/bin/env bash
# P2 bootstrap: install ONLY a root-owned lab helper executed as sgagent.
set -Eeuo pipefail
umask 077
[[ $(id -u) -eq 0 ]] || { echo 'ERROR: root required for installation' >&2; exit 2; }
source_dir=/vagrant
runtime=/opt/server-guardian/p2-runtime
state=/var/lib/server-guardian/agent-p2-fixtures
[[ -f "$source_dir/tools/p2_fixture_engine.py" && -f "$source_dir/tools/transaction_lab.py" ]] || {
  echo 'ERROR: P2 source files not synchronized' >&2; exit 2;
}
id sgagent >/dev/null 2>&1 || { echo 'ERROR: P1 sgagent missing' >&2; exit 2; }
[[ $(id -u sgagent) -ne 0 ]] || { echo 'ERROR: sgagent must be unprivileged' >&2; exit 2; }
if sudo -n -l -U sgagent 2>/dev/null | grep -Eq '^ *\(.*\)'; then
  echo 'ERROR: sgagent has sudo rules' >&2
  exit 2
fi
install -d -o root -g root -m 0755 "$runtime"
install -o root -g root -m 0644 "$source_dir/tools/p2_fixture_engine.py" "$runtime/p2_fixture_engine.py"
install -o root -g root -m 0644 "$source_dir/tools/transaction_lab.py" "$runtime/transaction_lab.py"
install -d -o sgagent -g sgagent -m 0700 "$state"
runuser -u sgagent -- /usr/bin/python3 "$runtime/p2_fixture_engine.py" initialize >/dev/null
runuser -u sgagent -- test ! -w "$runtime/p2_fixture_engine.py"
runuser -u sgagent -- test ! -w "$runtime/transaction_lab.py"
[[ "$(stat -c '%U:%G:%a' "$runtime")" == 'root:root:755' ]]
[[ "$(stat -c '%U:%G:%a' "$state")" == 'sgagent:sgagent:700' ]]
echo 'PASS: P2 unprivileged fixture runtime installed; no system hardening'
