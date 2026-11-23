#!/usr/bin/env bash
# Root-installed Unix socket broker, lab fixture only. Does not grant sudo.
set -Eeuo pipefail
umask 077
[[ $(id -u) -eq 0 ]] || exit 2
runtime=/opt/server-guardian/p2-broker
state=/var/lib/server-guardian/p2-broker-lab
[[ -d "$runtime" && ! -L "$runtime" ]] || exit 2
[[ "$(stat -c '%U:%G:%a' "$runtime")" == root:root:700 ]] || exit 2
[[ "$(stat -c '%U:%G:%a' "$state")" == root:root:700 ]] || exit 2
[[ "$(stat -c '%U:%G:%a' "$state/p2-policy.json")" == root:root:600 ]] || exit 2
id sgagent >/dev/null
for file in p2_socket_bridge.py p2_signed_policy.py p2_privileged_broker.py transaction_lab.py; do
    [[ -f "/vagrant/tools/$file" && ! -L "/vagrant/tools/$file" ]] || exit 2
done
# Install the bridge only: existing broker and policy are unchanged.
install -o root -g root -m 0600 /vagrant/tools/p2_socket_bridge.py "$runtime/p2_socket_bridge.py"
# The unprivileged client is read-only and contains no credential.
install -o root -g root -m 0644 /vagrant/tools/p2_socket_client.py \
    /opt/server-guardian/p2_socket_client.py
cat > /etc/systemd/system/sg00-p2-broker.socket <<'UNIT'
[Unit]
Description=Server Guardian P2 laboratory broker socket
[Socket]
ListenStream=/run/server-guardian/p2-broker.sock
SocketUser=root
SocketGroup=sgagent
SocketMode=0660
DirectoryMode=0755
RemoveOnStop=yes
[Install]
WantedBy=sockets.target
UNIT
cat > /etc/systemd/system/sg00-p2-broker.service <<'UNIT'
[Unit]
Description=Server Guardian P2 laboratory signed transaction broker
Requires=sg00-p2-broker.socket
After=sg00-p2-broker.socket
[Service]
Type=simple
User=root
Group=root
WorkingDirectory=/opt/server-guardian/p2-broker
ExecStart=/opt/server-guardian/agent-venv/bin/python /opt/server-guardian/p2-broker/p2_socket_bridge.py --serve
UMask=0077
NoNewPrivileges=yes
CapabilityBoundingSet=
AmbientCapabilities=
PrivateTmp=yes
ProtectSystem=strict
ProtectHome=yes
ReadWritePaths=/var/lib/server-guardian/p2-broker-lab
RestrictAddressFamilies=AF_UNIX
RestrictSUIDSGID=yes
LockPersonality=yes
SystemCallArchitectures=native
Restart=on-failure
RestartSec=2s
UNIT
chmod 0644 /etc/systemd/system/sg00-p2-broker.{socket,service}
systemctl daemon-reload
systemctl enable --now sg00-p2-broker.socket
# New code requires restarting only this lab service, not sshd or the VM.
if systemctl is-active --quiet sg00-p2-broker.service; then
    systemctl restart sg00-p2-broker.service
fi
systemctl is-active --quiet sg00-p2-broker.socket
runuser -u sgagent -- test ! -r "$runtime/p2_socket_bridge.py"
runuser -u sgagent -- test ! -r "$state/p2-policy.json"
runuser -u sgagent -- test ! -w "$runtime"
echo 'PASS: P2 Unix socket installed; root-only broker, sgagent transport access'
