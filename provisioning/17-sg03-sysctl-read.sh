#!/usr/bin/env bash
# SG00 read-only SG03 integration into the existing broker and forced-command.
set -Eeuo pipefail
trap 'rc=$?; printf "SG03_SYSCTL_READ_INSTALL=FAIL line=%s code=%s\n" "$LINENO" "$rc" >&2' ERR
umask 077
[[ $(id -u) -eq 0 ]] || exit 2
root=/opt/server-guardian/p2-broker
state=/var/lib/server-guardian/p2-broker-lab
agent=/opt/server-guardian
python=$agent/agent-venv/bin/python
[[ -d "$root" && ! -L "$root" && "$(stat -c '%U:%G:%a' "$root")" == root:root:700 ]] || exit 2
[[ -d "$state" && ! -L "$state" && "$(stat -c '%U:%G:%a' "$state")" == root:root:700 ]] || exit 2
[[ -f "$state/p2-policy.json" && ! -L "$state/p2-policy.json" ]] || exit 2
[[ -f "$agent/p2_agent_entry.py" && ! -L "$agent/p2_agent_entry.py" ]] || exit 2
[[ -x "$python" ]] || exit 2
systemctl is-active --quiet sg00-p2-broker.socket
files=(p2_socket_bridge.py sg00_sysctl_read.py sg00_sysctl_policy.py sg00_sysctl_runtime.py sg00_sysctl_envelope.py p2_agent_entry.py)
for name in "${files[@]}"; do
    path="/vagrant/tools/$name"
    [[ -f "$path" && ! -L "$path" ]] || exit 2
    "$python" -m py_compile "$path"
done
backup="$root/backup-sg03-sysctl-$(date -u +%Y%m%dT%H%M%SZ)-$$"
install -o root -g root -m 0700 -d "$backup"
cp -p "$root/p2_socket_bridge.py" "$backup/p2_socket_bridge.py"
cp -p "$agent/p2_agent_entry.py" "$backup/p2_agent_entry.py"
for name in p2_socket_bridge.py sg00_sysctl_read.py sg00_sysctl_policy.py sg00_sysctl_runtime.py sg00_sysctl_envelope.py; do
    install -o root -g root -m 0600 "/vagrant/tools/$name" "$root/$name"
done
install -o root -g root -m 0644 /vagrant/tools/sg00_sysctl_envelope.py "$agent/sg00_sysctl_envelope.py"
install -o root -g root -m 0644 /vagrant/tools/p2_agent_entry.py "$agent/p2_agent_entry.py"
runuser -u sgagent -- test ! -r "$root/sg00_sysctl_read.py"
runuser -u sgagent -- test ! -w "$agent/p2_agent_entry.py"
if systemctl is-active --quiet sg00-p2-broker.service; then
    systemctl restart sg00-p2-broker.service
fi
systemctl is-active --quiet sg00-p2-broker.socket
printf 'SG03_SYSCTL_READ_INSTALL=PASS readonly=yes same_broker=yes\n'
