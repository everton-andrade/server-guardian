#!/usr/bin/env bash
# Server Guardian v0.2.0: strictly disposable Ubuntu 22.04 + libvirt lab.
set -Eeuo pipefail
umask 027
SG_STAGE=network
# shellcheck source=provisioning/lib/common.sh
source /vagrant/provisioning/lib/common.sh

sg_require_root
[[ -f /etc/os-release ]] || sg_die '/etc/os-release not found'
# shellcheck disable=SC1091
source /etc/os-release
[[ "${ID:-}" == ubuntu && "${VERSION_ID:-}" == 22.04 ]] || \
  sg_die 'Only the generic Ubuntu 22.04 lab box is supported.'
for tool in python3 netplan networkctl resolvectl systemd-run \
  sha256sum systemctl openssl timeout cp install flock ip; do
  command -v "$tool" >/dev/null || sg_die "Missing preinstalled command: $tool"
done
[[ "$(systemctl is-active systemd-networkd)" == active ]] || \
  sg_die 'Only systemd-networkd is supported.'
[[ -d /vagrant/provisioning/assets ]] || \
  sg_die 'Rsync folder /vagrant absent. Use vagrant rsync.'

readonly ASSETS=/vagrant/provisioning/assets
readonly STATE=/var/lib/server-guardian-vagrant-v02
readonly ANCHOR=/etc/dnssec-trust-anchors.d/root.positive
readonly RESOLVED=/etc/systemd/resolved.conf
readonly DROPIN=/etc/systemd/resolved.conf.d/99-server-guardian-lab.conf
readonly NETPLAN=/etc/netplan/01-netcfg.yaml
readonly NETPLAN_DROPIN=/etc/netplan/99-server-guardian-lab.yaml
readonly ROLLBACK="$STATE/rollback.sh"
readonly ROOT_HASH='2c212250f1ec271109464e0db2f674f2b6b497da6a177d4d1b264fccb0f6d111'

[[ -f "$ASSETS/root.ds" && ! -L "$ASSETS/root.ds" ]] || \
  sg_die 'Missing packaged root.ds.'
[[ -f "$ASSETS/root.ds.sha256" ]] || \
  sg_die 'Missing packaged root.ds.sha256.'
( cd "$ASSETS" && sha256sum --check --status root.ds.sha256 ) || \
  sg_die 'Trust-anchor hash manifest failed.'
[[ "$(sha256sum "$ASSETS/root.ds" | cut -d' ' -f1)" == "$ROOT_HASH" ]] || \
  sg_die 'Unrecognized trust-anchor content (embedded fingerprint mismatch).'
grep -qxF '. IN DS 38696 8 2 683D2D0ACB8C9B712A1948B27F741219298D0A450D612C483AF444A4C0FB2B16' \
  "$ASSETS/root.ds" || sg_die 'KSK-2024 DS is missing.'
[[ -f "$NETPLAN" && -f "$RESOLVED" ]] || \
  sg_die 'Unexpected Ubuntu base image layout.'
[[ "$(ip -4 route show default | wc -l)" -eq 1 ]] || \
  sg_die 'Expected exactly one IPv4 default route.'

readonly RESOLVED_CONTENT='[Resolve]
DNS=1.1.1.1#cloudflare-dns.com 1.0.0.1#cloudflare-dns.com
FallbackDNS=
DNSSEC=yes
DNSOverTLS=yes
'
readonly NETPLAN_CONTENT='network:
  version: 2
  ethernets:
    eth0:
      dhcp4: true
      dhcp4-overrides:
        use-dns: false
'

install -d -m 0700 "$STATE" "$STATE/snapshots"
exec 8<"$STATE"
flock -n -x 8 || sg_die 'Another network provisioning run is active.'
for previous in "$STATE"/snapshots/*/pending; do
  [[ -f "$previous" ]] || continue
  [[ -f "${previous%/*}/committed" || -f "${previous%/*}/restored" ]] || \
    sg_die "Network recovery pending. Check VM console and snapshot ${previous%/*}."
done
install -m 0700 /vagrant/provisioning/rollback.sh "$ROLLBACK"
# Validate the existing format before taking any system-level action.
python3 - /vagrant/provisioning/config_edit.py "$NETPLAN" "$RESOLVED" <<'PY'
import importlib.util
import sys

spec = importlib.util.spec_from_file_location("sg_edit", sys.argv[1])
if spec is None or spec.loader is None:
    raise SystemExit("Cannot load network config validator")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
from pathlib import Path
module.remove_legacy_netplan_dns(Path(sys.argv[2]).read_text())
module.disable_legacy_resolved_dns(Path(sys.argv[3]).read_text())
PY

# Other static DNS declarations would be dangerous to override blindly.
if grep -RqsE '4\.2\.2\.[12]|208\.67\.220\.220' \
  /etc/netplan/00-installer-config.yaml; then
  sg_die 'Unexpected DNS in installer netplan file; no automatic edits.'
fi
# Fail rather than merge unknown third-party DNS overlays in a clean lab.
if grep -RsEl '^DNS=' /etc/systemd/resolved.conf.d/ 2>/dev/null | \
   grep -vFx "$DROPIN" >/dev/null; then
  sg_die 'Unknown systemd-resolved drop-in with DNS=; no automatic edits.'
fi

# A second successful provision does not create backups or reapply networking.
# If the disk is compliant but the live resolver is broken, do NOT skip repair.
config_compliant=true
if [[ ! -f "$ANCHOR" ]] || ! cmp -s "$ASSETS/root.ds" "$ANCHOR"; then
  config_compliant=false
fi
if [[ ! -d /etc/dnssec-trust-anchors.d ]] || \
   [[ "$(stat -c %a /etc/dnssec-trust-anchors.d)" != 755 ]] || \
   [[ "$(stat -c %u /etc/dnssec-trust-anchors.d)" != 0 ]]; then
  config_compliant=false
fi
if [[ -f "$ANCHOR" ]] && \
   { [[ "$(stat -c %a "$ANCHOR")" != 644 ]] || \
     [[ "$(stat -c %u "$ANCHOR")" != 0 ]]; }; then
  config_compliant=false
fi
if [[ ! -f "$DROPIN" ]] || \
   [[ "$(cat "$DROPIN")" != "${RESOLVED_CONTENT%$'\n'}" ]]; then
  config_compliant=false
fi
if [[ ! -f "$NETPLAN_DROPIN" ]] || \
   [[ "$(cat "$NETPLAN_DROPIN")" != "${NETPLAN_CONTENT%$'\n'}" ]]; then
  config_compliant=false
fi
if [[ "$(python3 /vagrant/provisioning/config_edit.py \
  netplan "$NETPLAN" --check-only)" == changed ]] || \
   [[ "$(python3 /vagrant/provisioning/config_edit.py \
  resolved "$RESOLVED" --check-only)" == changed ]]; then
  config_compliant=false
fi
netplan_paths=(/etc/netplan/*.yaml)
for path in "${netplan_paths[@]}"; do
  [[ -f "$path" && ! -L "$path" && "$(stat -c %u "$path")" == 0 ]] || \
    sg_die 'Unexpected Netplan file ownership, type, or link.'
  if [[ "$(stat -c %a "$path")" != 600 ]]; then
    case "$path" in
      "$NETPLAN"|"$NETPLAN_DROPIN"|/etc/netplan/00-installer-config.yaml) ;;
      *) sg_die "Netplan file outside the backup scope needs manual review: $path." ;;
    esac
    config_compliant=false
  fi
done
if [[ "$config_compliant" == true ]] && sg_dns_check && sg_tls_check; then
  sg_log 'PASS: already compliant; no backup or network changes.'
  exit 0
fi

snapshot="$(mktemp -d "$STATE/snapshots/run-XXXXXXXX")"
chmod 0700 "$snapshot"
mkdir -p "$snapshot/files"
paths=(
  "$RESOLVED" "$DROPIN" "$ANCHOR" "$NETPLAN" "$NETPLAN_DROPIN"
  /etc/netplan/00-installer-config.yaml
)
for path in "${paths[@]}"; do
  if [[ -e "$path" || -L "$path" ]]; then
    mkdir -p "$snapshot/files$(dirname "$path")"
    cp -a "$path" "$snapshot/files$path"
    printf 'present|%s\n' "$path" >> "$snapshot/manifest"
  else
    printf 'absent|%s\n' "$path" >> "$snapshot/manifest"
  fi
done

exec 9<"$snapshot"
flock -x 9
rollback_unit=''
recover() {
  local rc=$?
  trap - ERR EXIT
  exec 9<&-
  if [[ -f "$snapshot/pending" && ! -f "$snapshot/committed" ]]; then
    sg_log "Provisioning failed; attempting rollback (exit $rc)."
    if "$ROLLBACK" --automatic "$snapshot"; then
      cancel_rollback_timer
    else
      sg_log "Recovery pending. Check VM console and snapshot $snapshot." >&2
    fi
  fi
  exit "$rc"
}
cancel_rollback_timer() {
  if [[ -n "$rollback_unit" ]] && ! timeout 10 systemctl stop "${rollback_unit}.timer"; then
    sg_log "Could not stop ${rollback_unit}.timer. Recovery checks the snapshot state." >&2
  fi
}
trap recover ERR EXIT
rollback_unit="sg-lab-recover-$(date +%s)-$$"
touch "$snapshot/pending"
rollback_deadline=$((SECONDS + 120))
timeout 10 systemd-run --quiet --unit="$rollback_unit" --on-active=120s \
  /bin/bash "$ROLLBACK" --automatic "$snapshot" || sg_die 'Could not arm emergency rollback timer.'

install -d -m 0755 /etc/dnssec-trust-anchors.d \
  /etc/systemd/resolved.conf.d
# Correct the earlier v0.1 issue: resolver must be able to traverse this dir.
chmod 0755 /etc/dnssec-trust-anchors.d
chown root:root /etc/dnssec-trust-anchors.d
changed=false
if [[ ! -f "$ANCHOR" ]] || ! cmp -s "$ASSETS/root.ds" "$ANCHOR"; then
  [[ ! -L "$ANCHOR" ]] || sg_die 'Existing trust-anchor symlink: manual review required.'
  install -m 0644 "$ASSETS/root.ds" "$ANCHOR"
  changed=true
fi
chmod 0644 "$ANCHOR"
chown root:root "$ANCHOR"

edit_result="$(python3 /vagrant/provisioning/config_edit.py \
  resolved "$RESOLVED")"
[[ "$edit_result" == changed ]] && changed=true
edit_result="$(python3 /vagrant/provisioning/config_edit.py \
  netplan "$NETPLAN")"
[[ "$edit_result" == changed ]] && changed=true

if [[ ! -f "$DROPIN" ]] || \
   [[ "$(cat "$DROPIN")" != "${RESOLVED_CONTENT%$'\n'}" ]]; then
  printf '%s' "$RESOLVED_CONTENT" > "$DROPIN"
  chmod 0644 "$DROPIN"
  changed=true
fi
if [[ ! -f "$NETPLAN_DROPIN" ]] || \
   [[ "$(cat "$NETPLAN_DROPIN")" != "${NETPLAN_CONTENT%$'\n'}" ]]; then
  printf '%s' "$NETPLAN_CONTENT" > "$NETPLAN_DROPIN"
  chmod 0600 "$NETPLAN_DROPIN"
  changed=true
fi
# Only backed-up Netplan files may have their mode changed.
for path in "$NETPLAN" "$NETPLAN_DROPIN" /etc/netplan/00-installer-config.yaml; do
  [[ -e "$path" ]] || continue
  if [[ "$(stat -c %a "$path")" != 600 ]]; then
    chmod 0600 "$path"
    changed=true
  fi
done

timeout 15 netplan generate
if [[ "$changed" == true ]]; then
  sg_log 'Applying network configuration; automatic rollback armed (120s).'
else
  # Configuration on disk is compliant but the live resolver failed its
  # precheck; reapply under the same rollback guard rather than hiding drift.
  sg_log 'Reapplying network: live state was not compliant.'
fi
timeout 50 netplan apply
timeout 30 systemctl restart systemd-resolved
timeout 10 resolvectl flush-caches

if ! sg_dns_check; then
  sg_die 'DNSSEC/DoT validation failed; no APT operations were attempted.'
fi
if ! sg_tls_check; then
  sg_die 'TLS endpoint verification failed; no APT operations were attempted.'
fi
(( SECONDS < rollback_deadline )) || sg_die 'Network verification exceeded the rollback window.'
touch "$snapshot/committed"
cancel_rollback_timer
trap - ERR EXIT
sg_log 'PASS: DoT endpoint verified; DNSSEC positive/negative checks passed.'
sg_log "Snapshot retained for audit at $snapshot"
