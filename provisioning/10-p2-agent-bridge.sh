#!/usr/bin/env bash
# Install ONLY the P2 SSH dispatcher. Existing P1 identity and socket untouched.
set -Eeuo pipefail
umask 077
[[ $(id -u) -eq 0 ]] || exit 2
source_file=/vagrant/tools/p2_agent_entry.py
entry=/opt/server-guardian/p2_agent_entry.py
wrapper=/usr/local/libexec/sg00-agent-p1
[[ -f "$source_file" && ! -L "$source_file" ]] || exit 2
[[ "$(stat -c '%U:%G:%a' /opt/server-guardian/agent-home/.ssh/authorized_keys)" == root:root:644 ]] || exit 2
systemctl is-active --quiet sg00-p2-broker.socket || { echo 'P2 socket not running' >&2; exit 2; }
[[ -f /opt/server-guardian/p2_socket_client.py ]] || exit 2
[[ -f /var/lib/server-guardian/agent-p1/identity.json ]] || exit 2
# Ensure the dispatcher can import only the root-installed, immutable socket client.
install -o root -g root -m 0644 /vagrant/tools/p2_socket_client.py /opt/server-guardian/p2_socket_client.py
install -o root -g root -m 0644 "$source_file" "$entry"
# Script imports the client from the same root-owned directory.
cat > "$wrapper" <<'ENTRY'
#!/bin/sh
set -eu
[ -z "${SSH_ORIGINAL_COMMAND:-}" ] || exit 126
ulimit -c 0
ulimit -n 128
exec /usr/bin/setpriv --no-new-privs /opt/server-guardian/agent-venv/bin/python \
  /opt/server-guardian/p2_agent_entry.py --state /var/lib/server-guardian/agent-p1
ENTRY
chown root:root "$wrapper"
chmod 0755 "$wrapper"
# After re-running the P1 installer, it retains this dispatcher if installed.
runuser -u sgagent -- test -r "$entry"
runuser -u sgagent -- test ! -w "$entry"
runuser -u sgagent -- test ! -w "$wrapper"
runuser -u sgagent -- test ! -w /opt/server-guardian/p2_socket_client.py
[[ "$(stat -c '%U:%G:%a' "$entry")" == root:root:644 ]] || exit 2
[[ "$(stat -c '%U:%G:%a' "$wrapper")" == root:root:755 ]] || exit 2
echo 'PASS: SSH forced-command dispatches signed audit or fixed P2 fixture requests'
