#!/bin/bash
# Executado pelo Labs dentro de uma VM descartável, em namespace de montagem privado.
set -euo pipefail
test "$(id -u)" = 0
test -f /etc/systemd/system/guardian-fixture.service
systemd-detect-virt --vm --quiet
test "$(readlink /proc/self/ns/mnt)" != "$(readlink /proc/1/ns/mnt)"
proxy=http://127.0.0.1:18880
case "$#:${1:-}" in
  0:) ;;
  1:--verificar-gateway) proxy=http://10.0.2.2:18880 ;;
  *) exit 2 ;;
esac
work=$(mktemp -d /run/guardian-apt.XXXXXXXX)
trap 'umount /etc/apt/mirrors/debian-security.list /etc/apt/mirrors/debian.list 2>/dev/null || true; rm -r -- "$work"' EXIT
for f in debian debian-security; do
 sed 's|^https://|http://|' "/etc/apt/mirrors/$f.list" > "$work/$f.list"
 chmod 0644 "$work/$f.list"
 mount --bind "$work/$f.list" "/etc/apt/mirrors/$f.list"
done
opts=(-o "Acquire::http::Proxy=$proxy" -o Acquire::Languages=none -o Acquire::GzipIndexes=true -o Acquire::IndexTargets::deb-src::Sources::DefaultEnabled=false -o Dir::Cache::pkgcache= -o Dir::Cache::srcpkgcache= -o Acquire::Retries=1)
apt-get "${opts[@]}" update -qq --error-on=any
if [ "${1:-}" = --verificar-gateway ]; then
 grep -h '^Codename: trixie-security$' /var/lib/apt/lists/*security*InRelease
 exit
fi
DEBIAN_FRONTEND=noninteractive apt-get "${opts[@]}" install --no-install-recommends -y apt-show-versions
apt-get "${opts[@]}" update -qq --error-on=any
apt-show-versions -i
dpkg-query -W apt-show-versions
test -z "$(dpkg --audit)"
grep -h '^Suite:\|^Codename:' /var/lib/apt/lists/*security*InRelease
