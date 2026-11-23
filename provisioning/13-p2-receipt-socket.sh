#!/usr/bin/env bash
# Opt-in fixture-only bridge. No P1 keys, sudo grants, or production paths altered.
set -Eeuo pipefail
trap 'rc=$?; printf "SG00_P2_RECEIPT_SOCKET_INSTALL=FAIL line=%s exit=%s\n" "$LINENO" "$rc" >&2' ERR
umask 077
[[ $(id -u) -eq 0 ]] || exit 2
runtime=/opt/server-guardian/p2-broker
state=/var/lib/server-guardian/p2-broker-lab
entry=/opt/server-guardian/p2_agent_entry.py
python=/opt/server-guardian/agent-venv/bin/python
[[ -d "$runtime" && ! -L "$runtime" && "$(stat -c '%U:%G:%a' "$runtime")" == root:root:700 ]] || exit 2
[[ -d "$state" && ! -L "$state" && "$(stat -c '%U:%G:%a' "$state")" == root:root:700 ]] || exit 2
[[ "$(stat -c '%U:%G:%a' "$state/p2-receipt-signing.key")" == root:root:600 ]] || exit 2
[[ "$(stat -c '%U:%G:%a' "$entry")" == root:root:644 ]] || exit 2
[[ -x "$python" ]] || exit 2
systemctl is-active --quiet sg00-p2-broker.socket
for filename in p2_socket_bridge.py p2_execution_receipts.py p2_agent_entry.py; do
  [[ -f "/vagrant/tools/$filename" && ! -L "/vagrant/tools/$filename" ]] || exit 2
done
# Install and validate candidate code before restarting the fixture broker.
"$python" -m py_compile /vagrant/tools/p2_socket_bridge.py /vagrant/tools/p2_agent_entry.py
install -o root -g root -m 0600 /vagrant/tools/p2_socket_bridge.py "$runtime/p2_socket_bridge.py"
install -o root -g root -m 0644 /vagrant/tools/p2_agent_entry.py "$entry"
"$python" -m py_compile "$runtime/p2_socket_bridge.py" "$entry"
runuser -u sgagent -- test ! -w "$entry"
runuser -u sgagent -- test ! -r "$runtime/p2_socket_bridge.py"
runuser -u sgagent -- test ! -r "$state/p2-receipt-signing.key"
# Restart only fixture broker, not SSH or the VM.
if systemctl is-active --quiet sg00-p2-broker.service; then
  systemctl restart sg00-p2-broker.service
fi
systemctl is-active --quiet sg00-p2-broker.socket
printf 'SG00_P2_RECEIPT_SOCKET_INSTALL=PASS fixture_only=yes\n'
