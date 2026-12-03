"""Explicit local-root ownership handoff without changing kernel or managed files.

The predecessor, original backups and receipts remain in the journal. Only an
unchanged persistent control's declaration may advance to a newer version.
"""
import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID

from control_catalog import Catalog, digest, load
from persistent_sysctl import Configuration, PersistentTransactions, checked_snapshot
from p2_execution_receipts import DOMAIN, _signed_document
from p2_signed_policy import Denied, _policy, canonical
from sg00.identity import verify

SCHEMA = 'sg.controls.migration.v1'
TABLE = '''CREATE TABLE IF NOT EXISTS control_migrations
    (source TEXT PRIMARY KEY, target TEXT UNIQUE NOT NULL, plan TEXT NOT NULL, receipt TEXT NOT NULL)'''


class Migration:
    def __init__(self, transactions):
        self.txs = transactions
        self.db = transactions.db

    def plan(self, source, target, control, boot, io, config):
        source, target = str(UUID(source)), str(UUID(target))
        row = self.txs.row(source)
        if source == target or self.txs.row(target) or not row or row['phase'] != 'applied':
            raise Denied('Choose an applied predecessor and an unused successor transaction')
        old = load(json.loads(row['declaration']))
        keys = ('control_id', 'parameter', 'desired', 'scope', 'resource', 'privilege', 'editions')
        if any(old.declaration[k] != control.declaration[k] for k in keys) or control.declaration['scope'] != 'persistent':
            raise Denied('Migration must preserve resource, protection, scope and edition')
        version = lambda c: tuple(map(int, c.declaration['version'].split('.')))
        if version(old) >= version(control):
            raise Denied('Migration requires a newer control version')
        if type(row['original']) is not int or not -2147483648 <= row['original'] <= 2147483647:
            raise Denied('Invalid original runtime backup')
        backup = self.db.execute('SELECT * FROM persistent_files WHERE id=?', (source,)).fetchone()
        if not backup or backup['rollback_boot'] is not None:
            raise Denied('Missing or pending persistent backup')
        original = checked_snapshot(json.loads(backup['original']))
        installed = checked_snapshot(json.loads(backup['installed']))
        expected = dict(body=config.body, mode=0o644)
        if installed != expected or config.read() != expected or io.read() != control.desired:
            raise Denied('Current configuration or runtime differs from the approved protection')
        if any(c['blocking'] for c in config.conflicts()):
            raise Denied('Resolve conflicting persistent configuration before migration')
        owners = self.db.execute("SELECT id FROM control_changes WHERE parameter=? AND phase IN ('preparing','applied','restoring')", (control.parameter,)).fetchall()
        if [r[0] for r in owners] != [source] or self.txs.legacy_conflict(control.parameter, boot):
            raise Denied('Ambiguous resource ownership')
        from control_broker import parse_binding
        old_id, old_version, old_hash, plan_hash, expected_value = parse_binding(row['binding'])
        if (old_id, old_version, old_hash) != (old.id, old.declaration['version'], old.hash):
            raise Denied('Invalid predecessor binding')
        return dict(schema=SCHEMA, source=source, target=target, boot_id=boot,
                    predecessor=row, control=control.declaration,
                    original_file=original, installed_file=installed,
                    binding=control.binding(plan_hash, expected_value),
                    value_before=control.desired, value_after=control.desired,
                    backup=row['original'], runtime_changed=False, file_changed=False)

    def apply(self, approved, control, boot, io, config, signer):
        exists = self.db.execute("SELECT 1 FROM sqlite_master WHERE name='control_migrations'").fetchone()
        if exists:
            done = self.db.execute('SELECT plan,receipt FROM control_migrations WHERE source=?', (approved['source'],)).fetchone()
            if done:
                successor = self.txs.row(approved['target'])
                if (json.loads(done[0]) != approved or not successor or successor['phase'] != 'applied'
                        or successor['declaration'] != canonical(control.declaration).decode()
                        or io.read() != control.desired or config.read() != approved['installed_file']):
                    raise Denied('Migration already recorded; inspect successor state')
                return json.loads(done[1])
        current = self.plan(approved['source'], approved['target'], control, boot, io, config)
        if current != approved:
            raise Denied('Migration plan changed; inspect and approve a new plan')
        receipt = signer(dict(schema=SCHEMA, plan_sha256=digest(approved), plan=approved,
                              actor_uid=0, time=datetime.now(timezone.utc).isoformat()))
        self.db.execute(TABLE)
        with self.db:
            self.db.execute("UPDATE control_changes SET phase='migrated' WHERE id=? AND phase='applied'", (approved['source'],))
            self.db.execute('INSERT INTO control_changes VALUES (?,?,?,?,?,?,?)', (
                approved['target'], control.parameter, canonical(control.declaration).decode(),
                approved['binding'], boot, approved['backup'], 'applied'))
            self.db.execute('INSERT INTO persistent_files VALUES (?,?,?,NULL)', (
                approved['target'], json.dumps(approved['original_file']), json.dumps(approved['installed_file'])))
            self.db.execute('INSERT INTO control_migrations VALUES (?,?,?,?)', (
                approved['source'], approved['target'], json.dumps(approved), json.dumps(receipt)))
            for tx in (approved['source'], approved['target']):
                self.db.execute('INSERT INTO control_events(transaction_id,receipt) VALUES (?,?)', (tx, json.dumps(receipt)))
            if io.read() != control.desired or config.read() != approved['installed_file']:
                raise Denied('Resource changed during migration; journal handoff cancelled')
        return receipt


def verify_migration(receipt, pin):
    unsigned = dict(receipt)
    signature = unsigned.pop('signature')
    if not verify(DOMAIN + canonical(unsigned), signature, pin):
        raise Denied('Invalid migration signature')
    p = unsigned['plan']
    if (unsigned['schema'] != SCHEMA or unsigned['actor_uid'] != 0
            or unsigned['server_id'] != pin['server_id'] or unsigned['plan_sha256'] != digest(p)
            or p['schema'] != SCHEMA or p['runtime_changed'] is not False or p['file_changed'] is not False
            or p['value_before'] != p['value_after'] or p['value_after'] != load(p['control']).desired):
        raise Denied('Invalid migration postconditions')
    for key in ('source', 'target', 'boot_id'):
        str(UUID(p[key]))
    return dict(status='verified', source=p['source'], target=p['target'], plan_sha256=digest(p))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action', required=True)
    plan = sub.add_parser('plan')
    plan.add_argument('source')
    plan.add_argument('target')
    plan.add_argument('control')
    apply = sub.add_parser('apply')
    apply.add_argument('plan', type=Path)
    apply.add_argument('--confirm', action='store_true')
    proof = sub.add_parser('verify')
    proof.add_argument('receipt', type=Path)
    proof.add_argument('--pin', type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.action == 'verify':
            result = verify_migration(json.loads(args.receipt.read_text()), json.loads(args.pin.read_text()))
        else:
            if os.geteuid() != 0 or (args.action == 'apply' and not args.confirm):
                raise Denied('Local root and explicit --confirm required for migration')
            from control_broker import STATE, locked
            from sg00.inventory import os_release
            from sysctl_engine import Sysctl
            with locked(STATE) as txs:
                PersistentTransactions(txs)
                m = Migration(txs)
                approved = json.loads(args.plan.read_text()) if args.action == 'apply' else None
                control = Catalog().lookup(approved['control']['control_id'] if approved else args.control)
                if not control.applicable(os_release()):
                    raise Denied('Unsupported operating system')
                if 'free' not in control.declaration['editions']:
                    from control_entitlement import require_entitlement
                    require_entitlement(STATE, _policy(STATE, require_root=True)['server_id'])
                boot = Path('/proc/sys/kernel/random/boot_id').read_text().strip()
                io, config = Sysctl(control.parameter), Configuration(control)
                if approved:
                    def signer(body):
                        body['server_id'] = _policy(STATE, require_root=True)['server_id']
                        return _signed_document(STATE, body, require_root=True)
                    result = m.apply(approved, control, boot, io, config, signer)
                else:
                    result = m.plan(args.source, args.target, control, boot, io, config)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (ValueError, OSError, KeyError, TypeError) as exc:
        parser.exit(2, 'Migração interrompida; estado preservado: ' + str(exc) + '\n')


if __name__ == '__main__':
    main()
