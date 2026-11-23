#!/usr/bin/env bash
# Install the restricted signed Lynis route including fixed APT and artifacts.
set -Eeuo pipefail
trap 'rc=$?; printf "SG00_LYNIS_P3G_INSTALL=FAIL line=%s exit=%s\n" "$LINENO" "$rc" >&2' ERR
umask 077
[[ "$(id -u)" -eq 0 ]] || exit 2
runtime=/opt/server-guardian/p2-broker
state=/var/lib/server-guardian/p2-broker-lab
agent_dir=/opt/server-guardian
agent_entry=$agent_dir/p2_agent_entry.py
python=$agent_dir/agent-venv/bin/python
lynis_root=/var/lib/server-guardian/lynis-evidence
[[ -d "$runtime" && ! -L "$runtime" && "$(stat -c '%U:%G:%a' "$runtime")" == 'root:root:700' ]] || exit 2
[[ -d "$state" && ! -L "$state" && "$(stat -c '%U:%G:%a' "$state")" == 'root:root:700' ]] || exit 2
[[ -f "$state/p2-policy.json" && ! -L "$state/p2-policy.json" ]] || exit 2
[[ -f "$agent_entry" && ! -L "$agent_entry" && "$(stat -c '%U:%G:%a' "$agent_entry")" == 'root:root:644' ]] || exit 2
[[ -x "$python" ]] || exit 2
systemctl is-active --quiet sg00-p2-broker.socket
runtime_files=(p2_socket_bridge.py sg00_lynis_runtime.py sg00_lynis_signed_policy.py sg00_lynis_inspection.py sg00_lynis_backend.py sg00_lynis_apt_install.py sg00_lynis_provenance.py sg00_lynis_artifact_chunks.py sg00_lynis_envelope.py sg00_lynis_broker_receipts.py)
for filename in "${runtime_files[@]}" p2_agent_entry.py p2_socket_client.py sg00_lynis_envelope.py; do
  [[ -f "/vagrant/tools/$filename" && ! -L "/vagrant/tools/$filename" ]] || exit 2
done
# Detect malformed Python before any runtime replacement.
for filename in "${runtime_files[@]}" p2_agent_entry.py p2_socket_client.py sg00_lynis_envelope.py; do
  "$python" -m py_compile "/vagrant/tools/$filename"
done
if [[ ! -e "$lynis_root" ]]; then
  install -o root -g root -m 0700 -d "$lynis_root"
fi
[[ -d "$lynis_root" && ! -L "$lynis_root" && "$(stat -c '%U:%G:%a' "$lynis_root")" == 'root:root:700' ]] || exit 2
backup="$runtime/backup-p3d-$(date -u +%Y%m%dT%H%M%SZ)-$$"
install -o root -g root -m 0700 -d "$backup"
cp -p "$runtime/p2_socket_bridge.py" "$backup/p2_socket_bridge.py"
cp -p "$agent_entry" "$backup/p2_agent_entry.py"
cp -p "$agent_dir/p2_socket_client.py" "$backup/p2_socket_client.py"
for filename in "${runtime_files[@]}"; do
  install -o root -g root -m 0600 "/vagrant/tools/$filename" "$runtime/$filename"
done
install -o root -g root -m 0644 /vagrant/tools/sg00_lynis_envelope.py "$agent_dir/sg00_lynis_envelope.py"
install -o root -g root -m 0644 /vagrant/tools/p2_agent_entry.py "$agent_entry"
install -o root -g root -m 0644 /vagrant/tools/p2_socket_client.py "$agent_dir/p2_socket_client.py"
# The agent cannot write its code or read the root-only broker implementation.
runuser -u sgagent -- test ! -w "$agent_entry"
runuser -u sgagent -- test ! -r "$runtime/sg00_lynis_runtime.py"
runuser -u sgagent -- test ! -r "$lynis_root"
if systemctl is-active --quiet sg00-p2-broker.service; then
  systemctl restart sg00-p2-broker.service
fi
systemctl is-active --quiet sg00-p2-broker.socket
printf 'SG00_LYNIS_P3G_INSTALL=PASS signed_gate=yes apt_backend=yes active_socket=yes\n'
