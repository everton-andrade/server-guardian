"""Single runtime control, fs.protected_hardlinks. No caller-defined paths or values."""
import fcntl
import json
import os
import secrets
import sqlite3
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

from p2_execution_receipts import DOMAIN as RECEIPT_DOMAIN, _signed_document
from p2_execution_receipts import initialize_key, public_identity, KEY_NAME
from p2_signed_policy import Denied, _claim, _policy, canonical
from sg00.identity import identity_create, read_public, sign, verify, write_new
from sg00_sysctl_policy import _validate, _check_signature, unique_object
from sg00_sysctl_read import read_parameter

STATE = Path('/var/lib/server-guardian-hardlinks')
PARAM = 'fs.protected_hardlinks'
TARGET = Path('/proc/sys/fs/protected_hardlinks')
PURPOSE = 'sg03.hardlinks.runtime.v1'
DOMAIN = b'server-guardian/hardlinks/authorization/v1\0'
ACTIONS = ('status', 'apply', 'rollback')
RECEIPT = 'sg03.hardlinks.receipt.v1'


def read_current():
    return read_parameter(PARAM)['value']


def set_current(value):
    fd = os.open(TARGET, os.O_WRONLY | os.O_NOFOLLOW)
    try:
        data = b'1\n' if value == 1 else b'0\n'
        if os.write(fd, data) != len(data):
            raise OSError('Incomplete sysctl write')
    finally:
        os.close(fd)


def transition(db, request, boot, read, write):
    tx = request['execution_id']
    action = request['operation']
    db.execute('CREATE TABLE IF NOT EXISTS changes (id TEXT PRIMARY KEY, boot TEXT, original INTEGER, phase TEXT)')
    row = db.execute('SELECT boot, original, phase FROM changes WHERE id=?', (tx,)).fetchone()
    if row and (row[1] not in (0, 1) or row[2] not in (
            'preparing', 'applied', 'compliant', 'restoring', 'restored')):
        raise Denied('Invalid transaction journal entry')
    before = read()
    phase = row[2] if row else 'unknown'
    if action == 'apply':
        if row:
            if row[0] != boot or phase not in ('applied', 'compliant') or before != 1:
                raise Denied('Check transaction status before proceeding')
        else:
            active = db.execute("SELECT id FROM changes WHERE boot=? AND phase IN ('preparing','applied','restoring')", (boot,)).fetchone()
            if active:
                raise Denied('An existing transaction owns this setting: ' + active[0])
            phase = 'compliant' if before == 1 else 'preparing'
            db.execute('INSERT INTO changes VALUES (?,?,?,?)', (tx, boot, before, phase))
            db.commit()
            if phase == 'preparing':
                write(1)
                if read() != 1:
                    raise Denied('Verification failed; inspect and roll back')
                phase = 'applied'
    elif action == 'rollback':
        if not row or row[0] != boot:
            raise Denied('No transaction on this boot')
        if phase in ('applied', 'preparing', 'restoring'):
            if phase == 'applied' and before != 1:
                raise Denied('Value changed outside the transaction')
            db.execute("UPDATE changes SET phase='restoring' WHERE id=?", (tx,))
            db.commit()
            if before != row[1]:
                write(row[1])
            if read() != row[1]:
                raise Denied('Recovery pending')
            phase = 'restored'
    if action != 'status':
        db.execute('UPDATE changes SET phase=? WHERE id=?', (phase, tx))
        db.commit()
    after = read()
    if action == 'apply' and after != 1:
        raise Denied('Value changed before receipt; inspect transaction status')
    if action == 'rollback' and after != row[1]:
        raise Denied('Value differs from backup; inspect transaction status')
    return {'value_before': before, 'value_after': after, 'phase': phase,
            'boot_id': boot, 'transaction_boot': row[0] if row else (boot if action == 'apply' else None),
            'backup': row[1] if row else (before if action == 'apply' else None)}


def authorize(body):
    if os.geteuid() != 0 or not 0 < len(body) <= 4096:
        raise Denied('Invalid broker context or message length')
    req = json.loads(body, object_pairs_hook=unique_object)
    if not isinstance(req, dict):
        raise Denied('Expected object')
    policy = _policy(STATE, require_root=True)
    _validate(req, policy, datetime.now(timezone.utc), purpose=PURPOSE,
              operations=ACTIONS, parameters=(PARAM,))
    _check_signature(req, policy['controller_public_key'], DOMAIN)
    _claim(STATE, req)
    return req


def broker(body):
    req = authorize(body)
    # Keep the backup durable across the two separate kernel and SQLite writes.
    with (STATE / 'changes.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        db = sqlite3.connect(STATE / 'changes.sqlite3')
        try:
            policy = _policy(STATE, require_root=True)
            _validate(req, policy, datetime.now(timezone.utc), purpose=PURPOSE,
                      operations=ACTIONS, parameters=(PARAM,))
            _check_signature(req, policy["controller_public_key"], DOMAIN)
            boot = Path('/proc/sys/kernel/random/boot_id').read_text().strip()
            if req['operation'] == 'apply' and db.execute(
                    "SELECT 1 FROM sqlite_master WHERE name='control_changes'").fetchone():
                owned = db.execute("SELECT 1 FROM control_changes WHERE parameter=? AND (boot=? OR json_extract(declaration,'$.scope')='persistent') "
                                   "AND phase IN ('preparing','applied','restoring')",
                                   (PARAM, boot)).fetchone()
                if owned:
                    raise Denied('Resource owned by a control transaction')
            result = transition(db, req, Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
                                read_current, set_current)
            document = {'schema': RECEIPT, 'request': req, 'result': result}
            return _signed_document(STATE, document, require_root=True)
        finally:
            db.close()


def enroll(public):
    if os.geteuid() != 0:
        raise Denied('Root required for enrollment')
    controller = read_public(public, 'controller')
    STATE.mkdir(mode=0o700, exist_ok=True)
    if STATE.is_symlink() or STATE.stat().st_uid != 0 or STATE.stat().st_mode & 0o077:
        raise Denied('Unsafe enrollment directory')
    with (STATE / 'enroll.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        policy_file = STATE / 'p2-policy.json'
        if policy_file.exists():
            policy = _policy(STATE, require_root=True)
            if (policy['controller_id'], policy['controller_public_key']) != (controller['id'], controller['public_key']):
                raise Denied('Different Controller already enrolled')
        else:
            if not (STATE / KEY_NAME).exists():
                initialize_key(STATE)
            policy = {'controller_id': controller['id'], 'controller_public_key': controller['public_key'],
                      'server_id': str(uuid4())}
            write_new(policy_file, canonical(policy))
        return dict(public_identity(STATE), server_id=policy['server_id'])


def make_request(state, pin, action, transaction):
    controller = read_public(state / 'identity.json', 'controller')
    now = datetime.now(timezone.utc)
    req = dict(schema=1, purpose=PURPOSE, operation=action, parameter=PARAM,
               request_id=str(uuid4()), execution_id=transaction, controller_id=controller['id'],
               server_id=pin['server_id'], nonce=secrets.token_hex(24),
               issued_at=now.isoformat().replace('+00:00','Z'),
               expires_at=(now + timedelta(seconds=90)).isoformat().replace('+00:00','Z'))
    return dict(req, signature=sign(DOMAIN + canonical(req), state))


def run(args):
    import re
    import subprocess
    from uuid import UUID
    pin = json.loads(args.pin.read_text())
    tx = str(UUID(args.transaction))
    if args.action != 'status' and not args.confirm:
        raise Denied('Explicit --confirm required')
    request = make_request(args.state, pin, args.action, tx)
    command = ['sudo', '/opt/server-guardian-hardlinks/sg-hardlinks', 'broker']
    if args.host:
        if not re.fullmatch(r'[a-zA-Z0-9_][a-zA-Z0-9_.@-]*', args.host):
            raise Denied('Invalid SSH destination')
        command = ['ssh', '-T', '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes',
                   args.host, 'sudo -n /opt/server-guardian-hardlinks/sg-hardlinks broker']
    response = subprocess.run(command, input=canonical(request), stdout=subprocess.PIPE,
                              timeout=30, check=True)
    signed = json.loads(response.stdout, object_pairs_hook=unique_object)
    verify_receipt(signed, pin, read_public(args.state / 'identity.json', 'controller'), request)
    return signed


def verify_receipt(signed, pin, controller, expected=None):
    unsigned = signed.copy()
    signature = unsigned.pop('signature')
    request = unsigned['request']
    if (unsigned.get('schema') != RECEIPT or request.get('purpose') != PURPOSE
            or request.get('parameter') != PARAM or request.get('operation') not in ACTIONS
            or request.get('server_id') != pin['server_id']
            or request.get('controller_id') != controller['id']
            or (expected is not None and request != expected)
            or not verify(RECEIPT_DOMAIN + canonical(unsigned), signature, pin)):
        raise Denied('Invalid broker receipt')
    intent = request.copy()
    controller_signature = intent.pop('signature')
    if not verify(DOMAIN + canonical(intent), controller_signature, controller):
        raise Denied('Invalid controller signature')
    return unsigned['result']


def main():
    import argparse
    import subprocess
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest='cmd', required=True)
    init = subs.add_parser('init')
    init.add_argument('state', type=Path)
    enroll_parser = subs.add_parser('enroll')
    enroll_parser.add_argument('public', type=Path)
    subs.add_parser('broker')
    proof = subs.add_parser('verify')
    proof.add_argument('receipt', type=Path)
    proof.add_argument('--pin', required=True, type=Path)
    proof.add_argument('--controller', required=True, type=Path)
    action = subs.add_parser('run')
    action.add_argument('action', choices=ACTIONS)
    action.add_argument('transaction')
    action.add_argument('--state', required=True, type=Path)
    action.add_argument('--pin', required=True, type=Path)
    action.add_argument('--host')
    action.add_argument('--confirm', action='store_true')
    args = parser.parse_args()
    try:
        if args.cmd == 'init':
            result = identity_create(args.state, 'controller')
        elif args.cmd == 'enroll':
            result = enroll(args.public)
        elif args.cmd == 'verify':
            result = verify_receipt(
                json.loads(args.receipt.read_text(), object_pairs_hook=unique_object),
                json.loads(args.pin.read_text()), read_public(args.controller, 'controller'),
            )
        elif args.cmd == 'broker':
            result = broker(sys.stdin.buffer.read(4097))
        else:
            result = run(args)
        print(json.dumps(result, sort_keys=True))
    except (OSError, ValueError, KeyError, TypeError, sqlite3.Error, subprocess.SubprocessError) as exc:
        parser.exit(2, f'Server Guardian: {exc}\n')
