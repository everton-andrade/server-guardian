"""Commerce-owned private state; separate from accounts, keys and host recovery."""
from contextlib import contextmanager
import os
from pathlib import Path
import sqlite3
import stat


def private(path, directory=False):
    info=path.lstat()
    kind=stat.S_ISDIR if directory else stat.S_ISREG
    if not kind(info.st_mode) or info.st_uid!=os.getuid() or info.st_mode & 0o077 or (not directory and info.st_nlink!=1):
        raise ValueError('Commerce state must be private, owned and without links')


class Store:
    def __init__(self, directory):
        self.directory=Path(directory).absolute()
        root=Path(__file__).resolve().parents[4]
        if self.directory.resolve().is_relative_to(root):raise ValueError('Keep financial state outside source')
        self.directory.mkdir(parents=True,exist_ok=True,mode=0o700);private(self.directory,True)
        self.path=self.directory/'commerce.sqlite3'
        try:
            fd=os.open(self.path,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600);os.close(fd)
        except FileExistsError:pass
        with self.transaction() as db:
            tables={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if tables:
                if 'commerce_metadata' not in tables or [r[0] for r in db.execute('SELECT version FROM commerce_metadata')]!=[1]:raise ValueError('Unsupported commerce schema; preserve data')
                return
            db.execute('CREATE TABLE commerce_metadata(version INTEGER NOT NULL CHECK(version=1))')
            db.execute('INSERT INTO commerce_metadata VALUES(1)')
            db.execute('''CREATE TABLE contracts(organization TEXT PRIMARY KEY,amount INTEGER NOT NULL CHECK(amount>0),machines INTEGER NOT NULL CHECK(machines>0),starts TEXT NOT NULL,anchor INTEGER NOT NULL,active INTEGER NOT NULL DEFAULT 1)''')
            db.execute('''CREATE TABLE cycles(id TEXT PRIMARY KEY,organization TEXT NOT NULL REFERENCES contracts(organization),starts TEXT NOT NULL,ends TEXT NOT NULL,amount INTEGER NOT NULL,status TEXT NOT NULL,reference TEXT UNIQUE,paid_at TEXT,fiscal TEXT NOT NULL DEFAULT 'not_due',fiscal_reference TEXT,UNIQUE(organization,starts))''')
            db.execute('CREATE TABLE events(id INTEGER PRIMARY KEY,organization TEXT NOT NULL,cycle TEXT,action TEXT NOT NULL,at TEXT NOT NULL)')

    @contextmanager
    def transaction(self):
        private(self.directory,True);private(self.path)
        with sqlite3.connect(self.path,timeout=15) as db:
            db.row_factory=sqlite3.Row
            db.execute('PRAGMA foreign_keys=ON');db.execute('BEGIN IMMEDIATE')
            try:yield db
            except BaseException:db.rollback();raise
            else:db.commit()
