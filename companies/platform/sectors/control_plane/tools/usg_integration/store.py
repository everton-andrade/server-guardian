"""Transactional immutable imports; rollback switches data selection only."""

import os
import json
import sqlite3
from pathlib import Path
from .model import digest


class Store:
    def __init__(self, root):
        self.root = Path(root)
        self.root.mkdir(parents=True, mode=0o700, exist_ok=True)
        if (
            self.root.is_symlink()
            or self.root.stat().st_mode & 0o077
            or self.root.stat().st_uid != os.getuid()
        ):
            raise ValueError(
                "State directory must be private and owned by current user"
            )
        if (self.root / "usg.sqlite").is_symlink():
            raise ValueError("Symlink database prohibited")
        self.db = sqlite3.connect(self.root / "usg.sqlite")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.executescript(
            "CREATE TABLE IF NOT EXISTS reports(id TEXT PRIMARY KEY, raw BLOB NOT NULL, document TEXT NOT NULL); CREATE TABLE IF NOT EXISTS selections(seq INTEGER PRIMARY KEY, id TEXT NOT NULL REFERENCES reports(id));"
        )
        self.db.execute("PRAGMA foreign_keys=ON")

    def close(self):
        self.db.close()

    def put(self, raw, document):
        import hashlib

        if hashlib.sha256(raw).hexdigest() != document["raw_sha256"]:
            raise ValueError("Raw evidence mismatch")
        key = digest(document)
        with self.db:
            self.db.execute(
                "INSERT OR IGNORE INTO reports VALUES(?,?,?)",
                (key, raw, json.dumps(document, sort_keys=True)),
            )
            if self.active_id() != key:
                self.db.execute("INSERT INTO selections(id) VALUES(?)", (key,))
        return key

    def active_id(self):
        row = self.db.execute(
            "SELECT id FROM selections ORDER BY seq DESC LIMIT 1"
        ).fetchone()
        return row[0] if row else None

    def get(self, key=None):
        row = self.db.execute(
            "SELECT raw,document FROM reports WHERE id=?", (key or self.active_id(),)
        ).fetchone()
        if row is None:
            raise ValueError("Report not found")
        raw, doc = row
        document = json.loads(doc)
        import hashlib

        if (
            digest(document) != (key or self.active_id())
            or hashlib.sha256(raw).hexdigest() != document["raw_sha256"]
        ):
            raise ValueError("Stored evidence corrupted")
        return document

    def rollback(self, expected):
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            rows = self.db.execute(
                "SELECT seq,id FROM selections ORDER BY seq DESC LIMIT 2"
            ).fetchall()
            if len(rows) < 2 or rows[0][1] != expected:
                raise ValueError("Stale selection or no predecessor")
            self.db.execute("DELETE FROM selections WHERE seq=?", (rows[0][0],))
        return self.get()


def compare(before, after):
    if (
        before["provenance"] != after["provenance"]
        or before["scanner_profiles"] != after["scanner_profiles"]
        or before["scanner_targets"] != after["scanner_targets"]
    ):
        raise ValueError("Different scope/version/identity; direct comparison blocked")
    a = {r["id"]: r["result"] for r in before["rules"]}
    b = {r["id"]: r["result"] for r in after["rules"]}
    return [
        dict(id=k, before=a.get(k), after=b.get(k))
        for k in sorted(a.keys() | b.keys())
        if a.get(k) != b.get(k)
    ]
