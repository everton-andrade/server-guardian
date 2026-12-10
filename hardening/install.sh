#!/bin/bash
set -euo pipefail
umask 022
[[ $(id -u) == 0 ]] || { echo "Use sudo para instalar." >&2; exit 2; }
src=$(cd "$(dirname "$0")/.." && pwd)
/usr/bin/python3 -I -c 'import cryptography, sqlite3'
base=/opt/server-guardian-hardlinks
# Check the existing service before switching any executable code.
unit=/etc/systemd/system/server-guardian-persistence.service
if [[ -d /run/systemd/system ]]; then
    if [[ -L "$unit" ]]; then echo 'Recusado link no serviço gerenciado.' >&2; exit 2; fi
    if [[ -e "$unit" ]]; then
        head -n 1 "$unit" | grep -qx '# Managed by Server Guardian' || { echo 'Serviço existente não pertence ao Server Guardian.' >&2; exit 2; }
    fi
fi
install -d -o root -g root -m 0755 "$base"
if [[ ! -d /usr/local/bin ]]; then install -d -m 0755 /usr/local/bin; fi
exec 8<"$base"
flock -x 8
release=$(mktemp -d "$base/release.XXXXXXXX")
cleanup() {
    if [[ -d "$release" ]]; then rm -r -- "$release"; fi
}
trap cleanup EXIT
chmod 0755 "$release"
for module in sg_hardlinks p2_signed_policy p2_execution_receipts sg00_sysctl_policy sg00_sysctl_read sg00_hardening_contract sg00_control_registry control_catalog control_migration persistent_boot persistent_sysctl sysctl_selinux sysctl_engine control_broker control_entitlement controls_cli control_plans fleet_service application_probe fleet_groups fleet_report orchestrator; do
    install -m 0644 "$src/tools/$module.py" "$release/"
done
for package in sg00 server_guardian_core; do
    install -d -m 0755 "$release/$package"
    install -m 0644 "$src/sg-module00-controller-agent-v0.1/$package/"*.py "$release/$package/"
done
install -m 0644 "$src/hardening/entry.py" "$release/"
install -m 0644 "$src/hardening/controls_entry.py" "$release/"
install -m 0644 "$src/hardening/migration_entry.py" "$release/"
/usr/bin/python3 "$src/guardian-version.py" > "$release/product-identity.json"
chmod 0644 "$release/product-identity.json"
install -m 0644 "$src/hardening/server-guardian-persistence.service" "$release/boot.service"
install -d -m 0755 "$release/controls"
install -m 0644 "$src"/controls/SG-*.json "$release/controls/"
# SG08 remains the authority for commercial eligibility.
install -d -m 0755 "$release/modules"
install -m 0644 "$src/modules/__init__.py" "$release/modules/"
cp -R "$src/modules/module_08" "$release/modules/module_08"
find "$release/modules" -type d -name __pycache__ -prune -exec rm -r {} +
find "$release/modules" -type d -exec chmod 0755 {} +
find "$release/modules" -type f -exec chmod 0644 {} +
/usr/bin/python3 -I "$release/controls_entry.py" validate >/dev/null
/usr/bin/python3 -I "$release/entry.py" --help >/dev/null
digest=$(/usr/bin/python3 -I - "$release" <<'PYHASH'
import hashlib, pathlib, sys
root = pathlib.Path(sys.argv[1])
h = hashlib.sha256()
for path in sorted(root.rglob("*")):
    if path.is_file() and "__pycache__" not in path.parts:
        h.update(str(path.relative_to(root)).encode() + b"\0" + path.read_bytes())
print(h.hexdigest())
PYHASH
)
destination="$base/build-$digest"
if [[ -d "$destination" ]]; then
    diff -qr --exclude=__pycache__ "$release" "$destination" >/dev/null
else
    mv -T "$release" "$destination"
fi
ln -s "$destination" "$release.next"
mv -Tf "$release.next" "$base/current"
launcher=$(mktemp "$base/.launcher.XXXXXXXX")
printf '%s\n' '#!/bin/sh' 'exec /usr/bin/python3 -I /opt/server-guardian-hardlinks/current/entry.py "$@"' >"$launcher"
chmod 0755 "$launcher"
mv -Tf "$launcher" "$base/sg-hardlinks"
# Sudo policy uses the canonical path under /opt; PATH entry is for the user.
linkdir=$(mktemp -d /usr/local/bin/.sg-hardlinks.XXXXXXXX)
ln -s "$base/sg-hardlinks" "$linkdir/sg-hardlinks"
mv -Tf "$linkdir/sg-hardlinks" /usr/local/bin/sg-hardlinks
rmdir "$linkdir"
echo 'Instalado: /usr/local/bin/sg-hardlinks'

launcher=$(mktemp "$base/.controls.XXXXXXXX")
printf '%s\n' '#!/bin/sh' 'exec /usr/bin/python3 -I /opt/server-guardian-hardlinks/current/controls_entry.py "$@"' >"$launcher"
chmod 0755 "$launcher"
mv -Tf "$launcher" "$base/sg-controls"
ln -sfn "$base/sg-controls" /usr/local/bin/sg-controls
echo 'Instalado: /usr/local/bin/sg-controls'

if [[ -d /run/systemd/system ]]; then
    unit=/etc/systemd/system/server-guardian-persistence.service
    if [[ -L "$unit" ]]; then echo 'Recusado link no serviço gerenciado.' >&2; exit 2; fi
    if [[ -e "$unit" ]]; then
        head -n 1 "$unit" | grep -qx '# Managed by Server Guardian' || { echo 'Serviço existente não pertence ao Server Guardian.' >&2; exit 2; }
        install -d -m 0700 "$base/boot-service-backups"
        prior=$(sha256sum "$unit" | cut -d ' ' -f 1)
        if [[ ! -e "$base/boot-service-backups/$prior" ]]; then cp -p "$unit" "$base/boot-service-backups/$prior"; fi
    fi
    staged=$(mktemp /etc/systemd/system/.sg-persistence.XXXXXXXX)
    install -m 0644 "$destination/boot.service" "$staged"
    mv -Tf "$staged" "$unit"
    systemctl daemon-reload
    systemctl enable server-guardian-persistence.service >/dev/null
fi

launcher=$(mktemp "$base/.migration.XXXXXXXX")
printf '%s\n' '#!/bin/sh' 'exec /usr/bin/python3 -I /opt/server-guardian-hardlinks/current/migration_entry.py "$@"' >"$launcher"
chmod 0755 "$launcher"
mv -Tf "$launcher" "$base/sg-migrate"
ln -sfn "$base/sg-migrate" /usr/local/bin/sg-migrate
echo 'Instalado: /usr/local/bin/sg-migrate (migração local exige root)'
