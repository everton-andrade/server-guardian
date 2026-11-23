"""Module 00 stages 11-12: fail-closed transactional LAB fixture engine.

This is intentionally NOT a general-purpose system configuration writer.
Only a single regular file named fixtures/control.txt under an explicit lab
root is eligible. No sudo, remote execution, or production changes.
"""
from __future__ import annotations

from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import stat
from typing import Iterator
from uuid import UUID, uuid4

MAX_CONTENT = 4096
TRANSITIONS = {
    'prepared': {'applying', 'rolled_back'},
    'applying': {'verifying', 'rolled_back', 'pending_reconciliation'},
    'verifying': {'success', 'rolled_back', 'pending_reconciliation'},
    'success': set(),
    'rolled_back': set(),
    'pending_reconciliation': set(),
}


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sync_directory(path: Path) -> None:
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def read_regular(path: Path) -> bytes:
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        mode = os.fstat(fd).st_mode
        if not stat.S_ISREG(mode):
            raise ValueError('Refusing non-regular file')
        if os.fstat(fd).st_size > MAX_CONTENT:
            raise ValueError('File too large')
        with os.fdopen(fd, 'rb', closefd=False) as stream:
            data = stream.read(MAX_CONTENT + 1)
        if len(data) > MAX_CONTENT:
            raise ValueError('File too large')
        return data
    finally:
        os.close(fd)


def atomic_replace(path: Path, content: bytes, mode: int) -> None:
    if len(content) > MAX_CONTENT:
        raise ValueError('Payload too large')
    temporary = path.parent / f'.{path.name}.{uuid4().hex}.tmp'
    fd = os.open(temporary, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
    try:
        os.fchmod(fd, mode)
        with os.fdopen(fd, 'wb', closefd=False) as stream:
            stream.write(content)
            stream.flush()
        os.fsync(fd)
        os.replace(temporary, path)
        sync_directory(path.parent)
    finally:
        os.close(fd)
        temporary.unlink(missing_ok=True)


class LabTransactions:
    """Durable transaction journal, reversible fixture writes, recovery."""

    def __init__(self, root: Path) -> None:
        self.root = root.expanduser().absolute()
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        if self.root.is_symlink():
            raise ValueError('Symlink root refused')
        self.root.chmod(0o700)
        self.fixture_dir = self.root / 'fixtures'
        self.backup_dir = self.root / 'backups'
        for directory in (self.fixture_dir, self.backup_dir):
            if directory.is_symlink():
                raise ValueError('Symlink directory refused')
            directory.mkdir(mode=0o700, exist_ok=True)
            directory.chmod(0o700)
        self.target = self.fixture_dir / 'control.txt'
        self.database = self.root / 'transactions.sqlite3'
        if self.database.is_symlink():
            raise ValueError('Symlink database refused')
        self.lockfile = self.root / 'transactions.lock'
        if self.lockfile.is_symlink():
            raise ValueError('Symlink lock refused')
        with self._connect() as connection:
            connection.execute('CREATE TABLE IF NOT EXISTS transactions ('
                               'id TEXT PRIMARY KEY, status TEXT NOT NULL, '
                               'before_sha TEXT NOT NULL, after_sha TEXT NOT NULL, '
                               'backup_sha TEXT NOT NULL, mode INTEGER NOT NULL, '
                               'created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)')
            connection.execute('CREATE TABLE IF NOT EXISTS events ('
                               'id INTEGER PRIMARY KEY AUTOINCREMENT, '
                               'transaction_id TEXT NOT NULL, status TEXT NOT NULL, '
                               'created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)')

    def _connect(self) -> sqlite3.Connection:
        con = sqlite3.connect(self.database, timeout=15)
        os.chmod(self.database, 0o600)
        con.execute('PRAGMA busy_timeout=15000')
        con.execute('PRAGMA synchronous=FULL')
        return con

    @contextmanager
    def _locked(self) -> Iterator[None]:
        fd = os.open(self.lockfile, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            yield
        finally:
            fcntl.flock(fd, fcntl.LOCK_UN)
            os.close(fd)

    def initialize_fixture(self, data: bytes = b'baseline=secure\n') -> None:
        """Only for first-time lab initialization; never overwrite existing data."""
        with self._locked():
            if self.target.is_symlink():
                raise ValueError('Symlink target refused')
            if self.target.exists():
                read_regular(self.target)
                return
            fd = os.open(self.target, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
            try:
                os.write(fd, data)
                os.fsync(fd)
            finally:
                os.close(fd)
            sync_directory(self.fixture_dir)

    def _read(self) -> bytes:
        return read_regular(self.target)

    def _row(self, connection: sqlite3.Connection, txid: str) -> tuple:
        row = connection.execute('SELECT status,before_sha,after_sha,backup_sha,mode '
                                 'FROM transactions WHERE id=?', (str(UUID(txid)),)).fetchone()
        if row is None:
            raise ValueError('Unknown transaction')
        return row

    def _set(self, connection: sqlite3.Connection, txid: str, before: str, after: str) -> None:
        if after not in TRANSITIONS.get(before, set()):
            raise ValueError('Invalid transaction state transition')
        cursor = connection.execute('UPDATE transactions SET status=? '
                                    'WHERE id=? AND status=?', (after, txid, before))
        if cursor.rowcount != 1:
            raise ValueError('Stale transaction state')
        connection.execute('INSERT INTO events(transaction_id,status) VALUES (?,?)', (txid, after))

    def _backup(self, txid: str) -> Path:
        return self.backup_dir / f'{txid}.bak'

    def _active_guard(self, connection: sqlite3.Connection) -> None:
        active = connection.execute("SELECT count(*) FROM transactions WHERE status IN "
                                    "('prepared','applying','verifying','pending_reconciliation')").fetchone()[0]
        if active:
            raise ValueError('Unresolved transaction exists; refusing another change')

    def prepare(self, new_data: bytes) -> str:
        if not isinstance(new_data, bytes) or not new_data or len(new_data) > MAX_CONTENT:
            raise ValueError('Invalid content')
        with self._locked():
            original = self._read()
            mode = stat.S_IMODE(os.stat(self.target, follow_symlinks=False).st_mode)
            txid = str(uuid4())
            with self._connect() as con:
                self._active_guard(con)
                path = self._backup(txid)
                fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
                try:
                    os.write(fd, original)
                    os.fsync(fd)
                finally:
                    os.close(fd)
                sync_directory(self.backup_dir)
                con.execute('INSERT INTO transactions('
                            'id,status,before_sha,after_sha,backup_sha,mode) VALUES (?,?,?,?,?,?)',
                            (txid, 'prepared', digest(original), digest(new_data), digest(original), mode))
                con.execute('INSERT INTO events(transaction_id,status) VALUES (?,?)', (txid, 'prepared'))
            # The intended payload is stored only in memory by the caller.
            return txid

    def apply(self, txid: str, new_data: bytes, *, interrupt_after_write: bool = False) -> None:
        """Simulate power loss by leaving state 'applying' after durable write."""
        with self._locked():
            with self._connect() as con:
                status, before, after, _, mode = self._row(con, txid)
                if status != 'prepared' or digest(new_data) != after:
                    raise ValueError('Unexpected state or payload')
                if digest(self._read()) != before:
                    raise ValueError('Precondition drift')
                self._set(con, txid, 'prepared', 'applying')
            atomic_replace(self.target, new_data, mode)
            if interrupt_after_write:
                return
            with self._connect() as con:
                self._set(con, txid, 'applying', 'verifying')
                verified = digest(self._read()) == after
                next_status = 'success' if verified else 'pending_reconciliation'
                self._set(con, txid, 'verifying', next_status)
            if not verified:
                raise ValueError('Postcondition failed')

    def rollback(self, txid: str) -> None:
        with self._locked():
            with self._connect() as con:
                status, before, after, backup_sha, mode = self._row(con, txid)
                if status not in ('prepared', 'applying', 'verifying'):
                    raise ValueError('Rollback state not eligible')
                restored = read_regular(self._backup(txid))
                if digest(restored) != backup_sha or backup_sha != before:
                    raise ValueError('Backup integrity mismatch')
                current = digest(self._read())
                if current not in (before, after):
                    if status != 'prepared':
                        self._set(con, txid, status, 'pending_reconciliation')
                else:
                    if current != before:
                        atomic_replace(self.target, restored, mode)
                    self._set(con, txid, status, 'rolled_back')
                    return
            raise ValueError('Target drift: manual reconciliation required')

    def recover(self) -> list[dict[str, str]]:
        """Never resume a write automatically: recover by verified rollback only."""
        with self._connect() as con:
            rows = con.execute("SELECT id,status FROM transactions WHERE status IN "
                               "('prepared','applying','verifying','pending_reconciliation') "
                               "ORDER BY created_at,id").fetchall()
        result = []
        for txid, status in rows:
            if status == 'pending_reconciliation':
                result.append({'id': txid, 'status': status})
                continue
            try:
                self.rollback(txid)
                result.append({'id': txid, 'status': 'rolled_back'})
            except (OSError, ValueError, sqlite3.Error):
                # Even failed recovery must remain explicitly unresolved.
                with self._locked():
                    with self._connect() as con:
                        current = self._row(con, txid)[0]
                        if current in ('applying', 'verifying'):
                            self._set(con, txid, current, 'pending_reconciliation')
                result.append({'id': txid, 'status': 'pending_reconciliation'})
        return result

    def status(self, txid: str) -> str:
        with self._connect() as con:
            return self._row(con, txid)[0]

    def unresolved(self) -> list[str]:
        with self._connect() as con:
            return [row[0] for row in con.execute("SELECT id FROM transactions WHERE status IN "
                                                  "('prepared','applying','verifying','pending_reconciliation')")]
