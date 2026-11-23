#!/usr/bin/env bash
# Invoked by systemd timer (lost SSH) or by the network provisioner on failure.
set -Eeuo pipefail
umask 077

automatic=false
if [[ "${1:-}" == --automatic ]]; then
  automatic=true
  shift
fi
[[ $# -eq 1 ]] || exit 2
snapshot="$1"
[[ "$snapshot" == /var/lib/server-guardian-vagrant-v02/snapshots/* ]] || exit 2
[[ -d "$snapshot" && ! -L "$snapshot" && -s "$snapshot/manifest" ]] || exit 2
exec 9<"$snapshot"
flock -x 9
if [[ "$automatic" == true && ( -f "$snapshot/committed" || -f "$snapshot/restored" ) ]]; then
  exit 0
fi

report_pending() {
  local rc=$?
  if (( rc != 0 )); then
    printf '[rollback] Recovery pending. Check VM console and snapshot %s\n' "$snapshot" >&2
  fi
}
trap report_pending EXIT
touch "$snapshot/pending"
rm -f "$snapshot/committed" "$snapshot/restored"

while IFS='|' read -r state path; do
  case "$path" in
    /etc/systemd/resolved.conf|\
    /etc/systemd/resolved.conf.d/99-server-guardian-lab.conf|\
    /etc/dnssec-trust-anchors.d/root.positive|\
    /etc/netplan/00-installer-config.yaml|\
    /etc/netplan/01-netcfg.yaml|\
    /etc/netplan/99-server-guardian-lab.yaml) ;;
    *) exit 3 ;;
  esac
  if [[ "$state" == 'present' ]]; then
    cp -a "${snapshot}/files${path}" "$path"
  elif [[ "$state" == 'absent' ]]; then
    rm -f "$path"
  else
    exit 3
  fi
done < "$snapshot/manifest"

timeout 15 netplan generate
timeout 45 netplan apply
timeout 30 systemctl restart systemd-resolved
timeout 10 systemctl is-active --quiet systemd-resolved
[[ -n "$(ip -4 route show default)" ]]
touch "$snapshot/restored"
logger -t sg-lab-v02 "network configuration restored and applied locally: $snapshot" || true
printf '[rollback] Restored and applied network configuration locally from %s\n' "$snapshot"
