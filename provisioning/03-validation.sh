#!/usr/bin/env bash
set -Eeuo pipefail
umask 027
SG_STAGE=validation
# shellcheck source=provisioning/lib/common.sh
source /vagrant/provisioning/lib/common.sh
sg_require_root

readonly EVIDENCE_DIR=/var/log/server-guardian-lab
install -d -m 0750 "$EVIDENCE_DIR"
readonly OUT="$EVIDENCE_DIR/v0.2-network-report.txt"
readonly TMP="$(mktemp "$EVIDENCE_DIR/.validation.XXXXXXXX")"
cleanup() { rm -f "$TMP"; }
trap cleanup EXIT

# Explicit return codes: 'set -e' is suppressed inside an if-tested function.
validate_report() {
  local ip_list
  printf 'timestamp_utc=%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
  # shellcheck disable=SC1091
  . /etc/os-release || return 1
  printf 'os=%s-%s\n' "$ID" "$VERSION_ID"
  printf 'kernel=%s\n' "$(uname -r)"
  python3 --version || return 1
  git --version || return 1
  printf 'root_ds_sha256='
  sha256sum /etc/dnssec-trust-anchors.d/root.positive || return 1
  printf '\n=== resolver ===\n'
  resolvectl status || return 1
  printf '\n=== DNSSEC positive ===\n'
  resolvectl query cloudflare.com || return 1
  printf '\n=== DNSSEC negative ===\n'
  if resolvectl query sigfail.verteiltesysteme.net; then
    printf 'FAIL: invalid DNSSEC record was accepted\n'
    return 1
  fi
  printf 'Expected negative query failed; see final health verdict.\n'
  printf '\n=== health checks ===\n'
  sg_dns_check || return 1
  sg_tls_check || return 1
  ip_list="$(getent ahostsv4 archive.ubuntu.com)" || return 1
  [[ -n "$ip_list" ]] || return 1
  printf '%s\n' "${ip_list%%$'\n'*}"
  printf 'RESULT=PASS\n'
  return 0
}

if ! validate_report > "$TMP" 2>&1; then
  cat "$TMP" >&2
  sg_die 'Validation failed; no successful report written.'
fi
chmod 0640 "$TMP"
mv -f "$TMP" "$OUT"
sha256sum "$OUT" > "$OUT.sha256"
chmod 0640 "$OUT.sha256"
sg_log "PASS: evidence in $OUT (+ SHA-256)."
