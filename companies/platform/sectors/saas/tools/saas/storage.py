"""Private, versioned SQLite storage. The OS account owning this state is trusted."""
import os
import sqlite3
import stat
from contextlib import contextmanager
from pathlib import Path

from tools.controller_auth import closing_connection
from .models import SaaSError

CODE_ROOT = Path(__file__).resolve().parents[2]


def outside_code(path):
    if Path(path).resolve().is_relative_to(CODE_ROOT):
        raise SaaSError('unsafe_state', 'Guarde o estado e as sessões fora da pasta do código.')


SCHEMA = (
    'CREATE TABLE metadata(version INTEGER NOT NULL CHECK(version=1))',
    'CREATE TABLE organizations(id TEXT PRIMARY KEY,name TEXT NOT NULL,name_key TEXT NOT NULL UNIQUE,active INTEGER NOT NULL CHECK(active IN (0,1)))',
    '''CREATE TABLE users(id TEXT PRIMARY KEY,scope TEXT NOT NULL,name TEXT NOT NULL,
       organization_id TEXT REFERENCES organizations(id),role TEXT NOT NULL,
       active INTEGER NOT NULL CHECK(active IN (0,1)),salt BLOB NOT NULL,password BLOB NOT NULL,
       UNIQUE(scope,name), CHECK((organization_id IS NULL AND scope='platform' AND role='platform_admin')
       OR (organization_id IS NOT NULL AND scope=organization_id AND role IN ('admin','operator','reader'))))''',
    'CREATE TABLE sessions(hash TEXT PRIMARY KEY,user_id TEXT NOT NULL REFERENCES users(id),created REAL NOT NULL,expires REAL NOT NULL)',
    'CREATE TABLE failures(scope TEXT NOT NULL,name TEXT NOT NULL,attempts INTEGER NOT NULL,started REAL NOT NULL,locked_until REAL NOT NULL,PRIMARY KEY(scope,name))',
    'CREATE TABLE audit(id INTEGER PRIMARY KEY,at REAL NOT NULL,actor_id TEXT,organization_id TEXT,action TEXT NOT NULL,target TEXT NOT NULL,outcome TEXT NOT NULL)',
    'CREATE INDEX sessions_user ON sessions(user_id)',
    'CREATE INDEX audit_organization ON audit(organization_id,id)',
)


def private_file(path):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077 or info.st_nlink != 1:
        raise SaaSError('unsafe_state', 'Use arquivo privado, sem links, pertencente à conta do serviço.')


class Store:
    def __init__(self, directory):
        self.directory = Path(directory).absolute()
        outside_code(self.directory)
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        info = self.directory.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise SaaSError('unsafe_state', 'O diretório de estado precisa pertencer ao serviço e ter permissão 0700, sem symlink.')
        self.path = self.directory / 'saas.sqlite3'
        try:
            fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
            os.close(fd)
        except FileExistsError:
            pass
        private_file(self.path)
        with self.transaction() as db:
            tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if not tables:
                for statement in SCHEMA:
                    db.execute(statement)
                db.execute('INSERT INTO metadata VALUES (1)')
            elif 'metadata' not in tables or [r[0] for r in db.execute('SELECT version FROM metadata')] != [1]:
                raise SaaSError('unsupported_schema', 'Banco incompatível; preserve o estado e não tente reinicializá-lo.')

        from .operations_schema import initialize
        initialize(self)

    @contextmanager
    def transaction(self):
        private_file(self.path)
        with closing_connection(self.path) as db:
            db.row_factory = sqlite3.Row
            db.execute('PRAGMA foreign_keys=ON')
            db.execute('BEGIN IMMEDIATE')
            yield db
