#!/usr/bin/env bash
# Installs a fixed, root-only Lynis executor; preserves P2 broker sandbox.
set -Eeuo pipefail
trap 'rc=$?; printf "SG00_LYNIS_P3H_INSTALL=FAIL line=%s exit=%s\n" "$LINENO" "$rc" >&2' ERR
umask 077
[[ $(id -u) -eq 0 ]] || exit 2
runtime=/opt/server-guardian/p2-broker
state=/var/lib/server-guardian/p2-broker-lab
queue=/var/lib/server-guardian/lynis-installer
python=/opt/server-guardian/agent-venv/bin/python
[[ -d "$runtime" && ! -L "$runtime" && "$(stat -c '%U:%G:%a' "$runtime")" == root:root:700 ]] || exit 2
[[ -d "$state" && ! -L "$state" && "$(stat -c '%U:%G:%a' "$state")" == root:root:700 ]] || exit 2
[[ -x "$python" ]] || exit 2
systemctl is-active --quiet sg00-p2-broker.socket
for file in sg00_lynis_runtime.py sg00_lynis_queue.py sg00_lynis_executor.py; do
  [[ -f "/vagrant/tools/$file" && ! -L "/vagrant/tools/$file" ]] || exit 2
  "$python" -m py_compile "/vagrant/tools/$file"
done
for name in "$queue" "$queue/jobs" "$queue/processing" "$queue/results"; do
  if [[ ! -e "$name" ]]; then install -o root -g root -m 0700 -d "$name"; fi
  [[ -d "$name" && ! -L "$name" && "$(stat -c '%U:%G:%a' "$name")" == root:root:700 ]] || exit 2
done
# No pending jobs may be orphaned by an upgrade of the executor.
if find "$queue/jobs" "$queue/processing" -mindepth 1 -maxdepth 1 -print -quit | grep -q .; then
  echo 'SG00_LYNIS_P3H_INSTALL=FAIL pending_jobs_exist' >&2
  exit 2
fi
backup="$runtime/backup-p3h-$(date -u +%Y%m%dT%H%M%SZ)-$$"
install -o root -g root -m 0700 -d "$backup"
cp -p "$runtime/sg00_lynis_runtime.py" "$backup/sg00_lynis_runtime.py"
install -o root -g root -m 0600 /vagrant/tools/sg00_lynis_runtime.py "$runtime/sg00_lynis_runtime.py"
install -o root -g root -m 0600 /vagrant/tools/sg00_lynis_queue.py "$runtime/sg00_lynis_queue.py"
install -o root -g root -m 0600 /vagrant/tools/sg00_lynis_executor.py "$runtime/sg00_lynis_executor.py"
# P2 remains network-isolated, capability-free and ProtectSystem=strict.
# Only the queue is writable by the broker. This is not Agent access.
install -o root -g root -m 0755 -d /etc/systemd/system/sg00-p2-broker.service.d
cat > /etc/systemd/system/sg00-p2-broker.service.d/lynis-queue.conf <<UNIT
[Service]
ReadWritePaths=$queue
UNIT
cat > /etc/systemd/system/sg00-lynis-executor.path <<UNIT
[Unit]
Description=Server Guardian signed Lynis install queue trigger
[Path]
PathExistsGlob=$queue/jobs/*.json
Unit=sg00-lynis-executor.service
[Install]
WantedBy=multi-user.target
UNIT
cat > /etc/systemd/system/sg00-lynis-executor.service <<UNIT
[Unit]
Description=Server Guardian fixed Lynis installation executor
After=network-online.target
[Service]
Type=oneshot
User=root
Group=root
WorkingDirectory=$runtime
ExecStart=$python $runtime/sg00_lynis_executor.py
UMask=0077
PrivateTmp=yes
ProtectHome=yes
NoNewPrivileges=yes
RestrictSUIDSGID=no
LockPersonality=yes
SystemCallArchitectures=native
TimeoutStartSec=970
UNIT
chmod 0644 /etc/systemd/system/sg00-lynis-executor.{path,service} \
  /etc/systemd/system/sg00-p2-broker.service.d/lynis-queue.conf
systemctl daemon-reload
systemctl enable --now sg00-lynis-executor.path
if systemctl is-active --quiet sg00-p2-broker.service; then
  systemctl restart sg00-p2-broker.service
fi
systemctl is-active --quiet sg00-p2-broker.socket
systemctl is-active --quiet sg00-lynis-executor.path
runuser -u sgagent -- test ! -r "$queue"
runuser -u sgagent -- test ! -w "$queue"
runuser -u sgagent -- test ! -r "$runtime/sg00_lynis_executor.py"
echo 'SG00_LYNIS_P3H_INSTALL=PASS broker_sandbox=preserved dedicated_executor=yes'
