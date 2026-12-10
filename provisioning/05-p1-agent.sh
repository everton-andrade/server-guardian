#!/usr/bin/env bash
# P1 Ubuntu 22.04 lab only; explicit invocation, not a Vagrant provisioner.
set -Eeuo pipefail
umask 077
[[ $(id -u) -eq 0 ]] || { echo 'P1 requires root during installation' >&2; exit 2; }
readonly USER_NAME=sgagent
readonly HOME_DIR=/opt/server-guardian/agent-home
readonly ENV_DIR=/opt/server-guardian/agent-venv
readonly STATE=/var/lib/server-guardian/agent-p1
readonly PACKAGE=/vagrant/sg-module00-controller-agent-v0.1
readonly PUBLIC_SSH=/vagrant/sg-module00-controller-agent-v0.1/bootstrap/p1-ssh-public.pub
readonly CONTROLLER_SOURCE=/vagrant/sg-module00-controller-agent-v0.1/bootstrap/controller-public.json
readonly CONTROLLER=/opt/server-guardian/controller-public.json
readonly COMMAND_FILE=/usr/local/libexec/sg00-agent-p1
[[ -f "$PACKAGE/pyproject.toml" && -f "$CONTROLLER_SOURCE" && -f "$PUBLIC_SSH" ]] || {
  echo 'Missing P1 public enrollment material or package' >&2; exit 2;
}
command -v setpriv >/dev/null || { echo 'setpriv unavailable' >&2; exit 2; }
# Do not allow alternate commands in the authorized_keys line, or options injection.
IFS= read -r ssh_pub < "$PUBLIC_SSH"
[[ "$ssh_pub" =~ ^ssh-ed25519\ [A-Za-z0-9+/]+={0,3}(\ [A-Za-z0-9_.@-]+)?$ ]] || {
  echo 'Invalid SSH public key' >&2; exit 2;
}
if ! id "$USER_NAME" >/dev/null 2>&1; then
  useradd --system --no-create-home --home-dir "$HOME_DIR" --shell /bin/sh "$USER_NAME"
fi
[[ "$(id -u "$USER_NAME")" -ne 0 ]] || { echo 'Invalid Agent UID' >&2; exit 2; }
for forbidden_group in sudo adm docker lxd libvirt disk shadow; do
  if id -nG "$USER_NAME" | tr ' ' '\n' | grep -Fxq "$forbidden_group"; then
    echo "Agent has forbidden supplementary group: $forbidden_group" >&2
    exit 2
  fi
done
[[ "$(getent passwd "$USER_NAME" | cut -d: -f6)" == "$HOME_DIR" ]] || {
  echo 'Unexpected Agent home directory' >&2; exit 2;
}
install -d -o root -g root -m 0755 /opt/server-guardian
install -d -o root -g root -m 0755 "$HOME_DIR"
# Root-owned but readable/traversable by sshd and the service identity.
# This account can never change the trusted SSH authorization.
install -d -o root -g root -m 0755 "$HOME_DIR/.ssh"
# Never expose the Vagrant shared directory to the dedicated service identity.
# Copy public-only enrollment material to a root-controlled location.
[[ ! -L "$CONTROLLER_SOURCE" && -f "$CONTROLLER_SOURCE" ]] || {
  echo 'Unsafe Controller public-key source' >&2; exit 2;
}
install -o root -g root -m 0644 "$CONTROLLER_SOURCE" "$CONTROLLER"
install -d -o root -g root -m 0755 /usr/local/libexec
install -d -o root -g root -m 0755 /var/lib/server-guardian
install -d -o "$USER_NAME" -g "$USER_NAME" -m 0700 "$STATE"
# Build from a trusted lab source during explicit administrative enrollment.
# The runtime Agent cannot modify this root-owned virtual environment.
if [[ ! -x "$ENV_DIR/bin/python" ]]; then
  (umask 022; python3 -m venv "$ENV_DIR")
fi
(umask 022; "$ENV_DIR/bin/python" -m pip install --disable-pip-version-check --no-input "$PACKAGE" >/dev/null)
# Previous installations created with umask 077 may contain directories mode 0700.
# Allow traversal/reading of trusted root-owned code, but never grant Agent write access.
# This tree is dedicated to Python packages; private identities live under $STATE.
[[ ! -L "$ENV_DIR" && "$(stat -c '%U' "$ENV_DIR")" == root ]] || {
  echo 'Unsafe Agent virtual environment ownership/type' >&2; exit 2;
}
find -P "$ENV_DIR" -type d -exec chmod 0755 {} +
find -P "$ENV_DIR" -type f -exec chmod a+r,go-w {} +
"$ENV_DIR/bin/python" -c 'import sg00.agent, server_guardian_core'
runuser -u "$USER_NAME" -- "$ENV_DIR/bin/python" -c 'import sg00.agent, server_guardian_core'
# Refuse partial identity or accidental replacement.
if [[ ! -f "$STATE/identity.json" ]]; then
  [[ ! -e "$STATE/private.key" && ! -e "$STATE/controller.json" ]] || {
    echo 'Partial P1 identity; refusing to overwrite' >&2; exit 2;
  }
  runuser -u "$USER_NAME" -- "$ENV_DIR/bin/python" -m sg00.provision agent-init \
    --state "$STATE" --controller-public "$CONTROLLER" >/dev/null
fi
"$ENV_DIR/bin/python" - "$STATE" "$CONTROLLER" <<'PY'
import json
import pathlib
import sys
from sg00.identity import read_public
state = pathlib.Path(sys.argv[1])
expected = read_public(pathlib.Path(sys.argv[2]), 'controller')
actual = read_public(state / 'controller.json', 'controller')
assert expected == actual, 'P1 Controller identity changed'
read_public(state / 'identity.json', 'agent')
PY
# Fixed command: SSH_ORIGINAL_COMMAND cannot select any program or arguments.
cat > "$COMMAND_FILE" <<'SH'
#!/bin/sh
set -eu
[ -z "${SSH_ORIGINAL_COMMAND:-}" ] || exit 126
ulimit -c 0
ulimit -n 128
if [ -f /opt/server-guardian/p2_agent_entry.py ]; then
  exec /usr/bin/setpriv --no-new-privs /opt/server-guardian/agent-venv/bin/python \
    /opt/server-guardian/p2_agent_entry.py --state /var/lib/server-guardian/agent-p1
fi
exec /usr/bin/setpriv --no-new-privs /opt/server-guardian/agent-venv/bin/python \
  -m sg00.agent --state /var/lib/server-guardian/agent-p1
SH
chown root:root "$COMMAND_FILE"
chmod 0755 "$COMMAND_FILE"
# One exact authorized key; all SSH forwarding/PTY and client commands disabled.
# Root owns the home and .ssh: the Agent cannot edit its own SSH authorization.
AUTH_LINE="restrict,command=\"$COMMAND_FILE\" $ssh_pub"
printf '%s\n' "$AUTH_LINE" > "$HOME_DIR/.ssh/authorized_keys.tmp"
chown root:root "$HOME_DIR/.ssh/authorized_keys.tmp"
chmod 0644 "$HOME_DIR/.ssh/authorized_keys.tmp"
mv -f "$HOME_DIR/.ssh/authorized_keys.tmp" "$HOME_DIR/.ssh/authorized_keys"
# Fail closed if Agent can edit its own SSH permissions or enrollment identity.
for protected_path in "$HOME_DIR" "$HOME_DIR/.ssh" \
                      "$HOME_DIR/.ssh/authorized_keys" "$CONTROLLER"; do
  runuser -u "$USER_NAME" -- test ! -w "$protected_path" || {
    echo "Agent may modify root-controlled path: $protected_path" >&2; exit 2;
  }
done
[[ "$(stat -c '%U:%G:%a' "$HOME_DIR/.ssh")" == root:root:755 ]] || {
  echo 'Unsafe SSH directory permissions' >&2; exit 2;
}
[[ "$(stat -c '%U:%G:%a' "$HOME_DIR/.ssh/authorized_keys")" == root:root:644 ]] || {
  echo 'Unsafe authorized_keys permissions' >&2; exit 2;
}
# Reject unexpected write access to executable installation paths.
runuser -u "$USER_NAME" -- test ! -w "$COMMAND_FILE"
runuser -u "$USER_NAME" -- test ! -w "$ENV_DIR/lib"
runuser -u "$USER_NAME" -- test ! -w "$ENV_DIR/bin/python"
[[ "$(stat -c '%a' "$STATE")" == 700 ]] || { echo 'Unsafe state permissions' >&2; exit 2; }
echo 'PASS: P1 dedicated unprivileged Agent installed with forced SSH command'
