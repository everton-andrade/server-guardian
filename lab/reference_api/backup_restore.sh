#!/bin/bash
# Proves a logical backup on a separate disposable database. Never restores in place.
set -euo pipefail
[[ $EUID == 0 && ${1:-} == --lab ]] || { echo 'Use: sudo bash lab/reference_api/backup_restore.sh --lab'; exit 2; }
restore_db=sg_reference_restore_test
if runuser -u postgres -- psql -Atqc "SELECT 1 FROM pg_database WHERE datname='$restore_db'" | grep -qx 1; then
    echo 'Restore database already exists; refusing to overwrite it'; exit 2
fi
created=no
cleanup() {
    if [[ $created == yes ]]; then runuser -u postgres -- dropdb "$restore_db"; fi
    systemctl start sg-reference-api
}
trap cleanup EXIT
systemctl stop sg-reference-api
backup=/var/lib/sg-reference/backup.dump
runuser -u sg_reference -- pg_dump --format=custom --no-owner --file="$backup" sg_reference
chmod 0600 "$backup"
runuser -u postgres -- createdb -O sg_reference "$restore_db"
created=yes
runuser -u sg_reference -- pg_restore --exit-on-error --no-owner --no-privileges --dbname="$restore_db" "$backup"
cd /opt/server-guardian-reference/current
runuser -u sg_reference -- ./venv/bin/python - <<'PY'
import hashlib,json
from lab.reference_api.db import Database
names=['schema_migrations','tenants','customers','products','orders','payments','refunds','idempotency','webhook_events']
def fingerprint(name):
    db=Database('dbname='+name+' user=sg_reference host=/var/run/postgresql')
    rows={}
    with db.transaction() as conn:
        for table in names:
            data=[json.dumps(r,sort_keys=True,default=str) for r in conn.execute('SELECT * FROM '+table)]
            rows[table]=sorted(data)
    return hashlib.sha256(json.dumps(rows,sort_keys=True).encode()).hexdigest()
assert fingerprint('sg_reference')==fingerprint('sg_reference_restore_test')
print('Logical backup restored into isolated database; all table contents match')
PY
