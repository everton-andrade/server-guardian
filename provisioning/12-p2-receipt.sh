#!/usr/bin/env bash
# Opt-in installation. No restart and no replacement of socket bridge.
set -Eeuo pipefail
umask 077
[[ $(id -u) -eq 0 ]] || exit 2
runtime=/opt/server-guardian/p2-broker
state=/var/lib/server-guardian/p2-broker-lab
[[ -d "$runtime" && ! -L "$runtime" ]] || exit 2
[[ "$(stat -c '%U:%G:%a' "$runtime")" == 'root:root:700' ]] || exit 2
[[ "$(stat -c '%U:%G:%a' "$state")" == 'root:root:700' ]] || exit 2
for file in p2_execution_receipts.py p2_attested_gateway.py; do
  [[ -f "/vagrant/tools/$file" && ! -L "/vagrant/tools/$file" ]] || exit 2
  install -o root -g root -m 0600 "/vagrant/tools/$file" "$runtime/$file"
done
python=/opt/server-guardian/agent-venv/bin/python
[[ -x "$python" ]] || exit 2
if [[ ! -e "$state/p2-receipt-signing.key" ]]; then
  "$python" "$runtime/p2_attested_gateway.py" init-key >/dev/null
fi
[[ "$(stat -c '%U:%G:%a' "$state/p2-receipt-signing.key")" == 'root:root:600' ]] || exit 2
runuser -u sgagent -- test ! -r "$state/p2-receipt-signing.key"
runuser -u sgagent -- test ! -r "$runtime/p2_attested_gateway.py"
"$python" "$runtime/p2_attested_gateway.py" public
printf 'SG00_P2_RECEIPT_INSTALL=PASS fixture_only=yes active_socket_unchanged=yes\n'
