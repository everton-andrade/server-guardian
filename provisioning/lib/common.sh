#!/usr/bin/env bash
# Shared lab-only diagnostics. Never downgrade DNSSEC or DoT.

sg_log() { printf '[%s] %s\n' "${SG_STAGE:-lab}" "$*"; }
sg_die() { sg_log "ERROR: $*" >&2; exit 1; }

sg_require_root() {
  [[ "$(id -u)" -eq 0 ]] || sg_die 'Run as root.'
}

sg_dns_check() {
  local positive negative status
  status="$(timeout 10 resolvectl status)" || return 1
  grep -qE 'DNSSEC=yes/supported' <<< "$status" || return 1
  grep -qE '\+DNSOverTLS' <<< "$status" || return 1
  grep -q '1.1.1.1#cloudflare-dns.com' <<< "$status" || return 1
  # No plaintext/global legacy resolver is allowed in the clean VM.
  if grep -Eq '4\.2\.2\.[12]|208\.67\.220\.220|192\.168\.121\.1' \
    <<< "$status"; then
    return 1
  fi
  positive="$(timeout 15 resolvectl query cloudflare.com)" || return 1
  grep -q 'Data is authenticated: yes' <<< "$positive" || return 1
  grep -q 'Data was acquired via local or encrypted transport: yes' \
    <<< "$positive" || return 1
  if negative="$(timeout 15 resolvectl query \
    sigfail.verteiltesysteme.net 2>&1)"; then
    return 1
  fi
  grep -q 'DNSSEC validation failed: invalid' <<< "$negative" || return 1
  return 0
}

sg_tls_check() {
  local output
  command -v openssl >/dev/null || return 1
  output="$(timeout 12 openssl s_client -connect 1.1.1.1:853 \
    -servername cloudflare-dns.com -verify_hostname cloudflare-dns.com \
    -verify_return_error </dev/null 2>&1)" || return 1
  grep -q 'Verify return code: 0 (ok)' <<< "$output"
}
