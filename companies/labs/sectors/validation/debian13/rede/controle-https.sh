#!/bin/bash
# Controle opcional do Labs. Instalação exclusiva no clone de referência.
set -euo pipefail
umask 077
systemd-detect-virt --vm --quiet
test "$(id -u)" = 0
test -f /etc/systemd/system/guardian-fixture.service
cd /opt/sg-net
test -f /var/lib/guardian-labs-campanha/etapas.json
exec 8>/run/sg-net-https.lock
flock -x 8
state=/var/lib/sg-net-https
conf=/etc/nftables.conf
timer=sg-net-https-resgate
case "${1:-}" in
 preparar)
    shift
    test ! -e "$state"
    cmp "$conf" firewall-referencia.nft
    if nft list table inet guardian_https >/dev/null 2>&1; then exit 1; fi
    staging=$(mktemp -d /var/lib/.sg-net-https.XXXXXXXX)
    trap 'rm -rf -- "$staging"' EXIT
    cp -p "$conf" "$staging/original"
    python3 politica_https.py "$@" > "$staging/regra"
    cat "$staging/original" "$staging/regra" > "$staging/ativo"
    nft -c -f "$staging/regra"
    systemd-run --collect --unit="$timer" --on-active=120s /bin/bash /opt/sg-net/controle-https.sh restaurar
    mv -T "$staging" "$state"
    nft -f "$state/regra"
    ;;
 confirmar)
    test -f "$state/regra"
    systemctl is-active --quiet "$timer.timer"
    cmp "$conf" "$state/original"
    nft list table inet guardian_https >/dev/null
    nft -c -f "$state/ativo"
    tmp=$(mktemp /etc/.sg-net-https.XXXXXXXX)
    trap 'rm -f "$tmp"' EXIT
    cp -p "$state/original" "$tmp"
    cat "$state/ativo" > "$tmp"
    mv -T "$tmp" "$conf"
    systemctl stop "$timer.timer"
    ;;
 restaurar)
    test -d "$state" || exit 0
    if cmp -s "$conf" "$state/ativo"; then
      tmp=$(mktemp /etc/.sg-net-https.XXXXXXXX)
      trap 'rm -f "$tmp"' EXIT
      cp -p "$state/original" "$tmp"
      mv -T "$tmp" "$conf"
    else cmp "$conf" "$state/original"; fi
    if nft list table inet guardian_https >/dev/null 2>&1; then nft delete table inet guardian_https; fi
    if systemctl is-active --quiet "$timer.timer"; then systemctl stop "$timer.timer"; fi
    rm -r "$state"
    ;;
 *) echo 'Use preparar IP [...], confirmar ou restaurar.' >&2; exit 2;;
esac
