"""Real SQLite persistence and isolated rollback rehearsal; never edits original data."""
import hashlib
from pathlib import Path
import sqlite3
import tempfile
from .storage import check
from .schema import FIELDS,integer


def rehearse(directory):
    directory=Path(directory).resolve();check(directory);source=directory/'dataset.sqlite3'
    before=hashlib.sha256(source.read_bytes()).hexdigest()
    with tempfile.TemporaryDirectory(prefix='guardian-data-recovery-') as temporary:
        copy=Path(temporary)/'copy.sqlite3'
        with sqlite3.connect(source.as_uri()+'?mode=ro',uri=True) as original,sqlite3.connect(copy) as target:original.backup(target)
        with sqlite3.connect(copy) as db:
            baseline=list(db.iterdump());tables={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            table=next(t for t in FIELDS if t in tables and any(integer(f) for f in FIELDS[t].split()))
            field=next(f for f in FIELDS[table].split() if integer(f));identifier,value=db.execute('SELECT id,"'+field+'" FROM "'+table+'" LIMIT 1').fetchone()
            db.execute('BEGIN');db.execute('UPDATE "'+table+'" SET "'+field+'"="'+field+'"+1 WHERE id=?',(identifier,))
            if db.execute('SELECT "'+field+'" FROM "'+table+'" WHERE id=?',(identifier,)).fetchone()[0]!=value+1:raise ValueError('Mutation was not exercised')
            db.rollback()
        with sqlite3.connect(copy) as reopened:
            if list(reopened.iterdump())!=baseline or reopened.execute('PRAGMA integrity_check').fetchone()[0]!='ok':raise ValueError('Rollback/persistence mismatch')
    if hashlib.sha256(source.read_bytes()).hexdigest()!=before:raise ValueError('Original dataset changed')
    return dict(schema='sg.lab.dataset.recovery.v1',status='passed',sqlite_backup=True,mutation_exercised=True,rollback_verified=True,reopened_verified=True,original_unchanged=True,
                scope='Local SQLite backup/transaction rollback in a disposable copy; no OS hardening, reboot, customer application or production backup qualification')
