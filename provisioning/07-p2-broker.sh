#!/usr/bin/env bash
# Install a root-only, fixed-target transaction broker in the Ubuntu lab.
set -Eeuo pipefail
umask 077
[[ $(id -u) -eq 0 ]] || { echo 'ERROR: installer requires root' >&2; exit 2; }
source=/vagrant/tools
runtime=/opt/server-guardian/p2-broker
state=/var/lib/server-guardian/p2-broker-lab
[[ -f "$source/p2_privileged_broker.py" && -f "$source/transaction_lab.py" ]] || {
  echo 'ERROR: synchronize Vagrant files first' >&2; exit 2;
}
# Refuse to replace any existing, unexpected install/state path.
for path in "$runtime" "$state"; do
  [[ ! -L "$path" ]] || { echo "ERROR: symlink: $path" >&2; exit 2; }
done
if [[ -e "$state" ]]; then
  [[ "$(stat -c '%U:%G:%a' "$state")" == root:root:700 ]] || {
    echo 'ERROR: existing state has unsafe ownership or mode' >&2; exit 2;
  }
fi
install -d -o root -g root -m 0755 /opt/server-guardian
install -d -o root -g root -m 0700 "$runtime"
install -d -o root -g root -m 0700 "$state"
for filename in p2_privileged_broker.py transaction_lab.py; do
  [[ ! -L "$source/$filename" ]] || { echo 'ERROR: source symlink' >&2; exit 2; }
  install -o root -g root -m 0600 "$source/$filename" "$runtime/$filename"
done
# The sgagent identity must have no direct entry point into the broker.
id sgagent >/dev/null || { echo 'ERROR: P1 missing' >&2; exit 2; }
runuser -u sgagent -- test ! -r "$runtime/p2_privileged_broker.py"
runuser -u sgagent -- test ! -w "$runtime"
runuser -u sgagent -- test ! -r "$state"
[[ "$(stat -c '%U:%G:%a' "$runtime")" == root:root:700 ]]
[[ "$(stat -c '%U:%G:%a' "$state")" == root:root:700 ]]
/usr/bin/python3 "$runtime/p2_privileged_broker.py" initialize >/dev/null
printf 'PASS: restricted P2 broker installed, root-only and fixture-only\n'
