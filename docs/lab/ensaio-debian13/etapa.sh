#!/bin/bash
# Exclusivamente dentro da VM Debian 13 de laboratório, na conta tester.
set -euo pipefail
umask 077
here=$(cd "$(dirname "$0")" && pwd)
bench=/opt/guardian-bench
phase=${1:?informe raw, before, applied, rebooted ou restored}
dest="$HOME/results/$phase"
[[ $(id -un) == tester && ! -e "$dest" && -f "$bench/lynis/lynis" ]]
[[ $(systemd-detect-virt --vm) == qemu || $(systemd-detect-virt --vm) == kvm ]]
case $phase in
 raw) bash "$here/measure.sh" raw; exit ;;
 before)
  sudo grep -q "^hardening_index=" "$HOME/results/raw/lynis.dat"
  sudo install -m644 "$here/fixture.py" "$bench/fixture.py"
  sudo install -m644 "$here/fixture.service" /etc/systemd/system/guardian-fixture.service
  python3 "$bench/fixture.py" init
  sudo systemctl daemon-reload
  sudo systemctl enable --now guardian-fixture
  for i in {1..20}; do
    if python3 "$bench/fixture.py" probe >/dev/null 2>&1; then break; fi
    sleep 1
  done
  python3 "$bench/fixture.py" probe
  ;;
 applied)
  [[ -f "$HOME/results/before/api.json" ]]
  sudo bash "$bench/server-guardian/hardening/install.sh"
  python3 "$here/catalogo.py" apply
  ;;
 rebooted|restored)
  previous=applied
  if [[ $phase == restored ]]; then previous=rebooted; fi
  [[ $(cat "/proc/sys/kernel/random/boot_id") != $(cat "$HOME/results/$previous/boot") ]]
  python3 "$here/catalogo.py" "$phase"
  ;;
 *) exit 2 ;;
esac
bash "$here/measure.sh" "$phase"
python3 "$here/deteccao.py" > "$dest/deteccao.json"
sudo python3 "$here/observar.py" > "$dest/visibility.json"
python3 "$bench/fixture.py" probe > "$dest/api.json"
cd "$bench/server-guardian"
sudo python3 guardian-security.py audit --output "$dest/security"
rc=0
sudo python3 guardian-profiles.py run --output "$dest/profiles" || rc=$?
[[ $rc == 0 || $rc == 2 ]]
sudo test -s "$dest/profiles/resultado.json"
