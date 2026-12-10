"""Private case storage owned by the local Response service account."""
import os
import sqlite3
import stat
from contextlib import contextmanager
from pathlib import Path


def private(path, directory=False):
    info = path.lstat()
    kind = stat.S_ISDIR if directory else stat.S_ISREG
    if (not kind(info.st_mode) or info.st_uid != os.getuid()
            or info.st_mode & 0o077 or (not directory and info.st_nlink != 1)):
        raise PermissionError('Use estado privado, sem links, da conta de serviço.')


class Store:
    def __init__(self, directory):
        self.directory = Path(directory).absolute()
        if self.directory.resolve().is_relative_to(Path(__file__).resolve().parents[4]):
            raise ValueError('Guarde os casos fora do código.')
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        private(self.directory, directory=True)
        self.path = self.directory / 'response.sqlite3'
        try:
            fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
            os.close(fd)
        except FileExistsError:
            pass
        with self.transaction() as db:
            version = db.execute('PRAGMA user_version').fetchone()[0]
            if version == 1:
                return
            if version != 0 or db.execute('SELECT 1 FROM sqlite_master LIMIT 1').fetchone():
                raise ValueError('Versão incompatível do banco de incidentes.')
            db.execute('''CREATE TABLE cases (
                id TEXT PRIMARY KEY, organization TEXT NOT NULL, machine TEXT NOT NULL,
                agent TEXT NOT NULL, ticket TEXT NOT NULL, summary TEXT NOT NULL,
                expires REAL NOT NULL, closed INTEGER NOT NULL DEFAULT 0)''')
            db.execute('''CREATE TABLE events (
                id INTEGER PRIMARY KEY, case_id TEXT NOT NULL REFERENCES cases(id),
                operator TEXT NOT NULL, at REAL NOT NULL, action TEXT NOT NULL,
                detail TEXT NOT NULL)''')
            db.execute('CREATE INDEX case_events ON events(case_id, id)')
            db.execute('PRAGMA user_version=1')

    @contextmanager
    def transaction(self):
        private(self.directory, directory=True)
        private(self.path)
        db = sqlite3.connect(self.path)
        try:
            db.row_factory = sqlite3.Row
            db.execute('PRAGMA foreign_keys=ON')
            db.execute('BEGIN IMMEDIATE')
            with db:
                yield db
        finally:
            db.close()
