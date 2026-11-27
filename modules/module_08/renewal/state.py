"""Local monotonic counters for supplier-signed commercial documents.

Protection is relative to an intact local DB. Full offline rollback of both
program and DB remains possible for an administrator with filesystem control.
"""

from __future__ import annotations

import os
import sqlite3
import stat
from pathlib import Path
from typing import Mapping

from .contracts import SignedRenewal, SignedRevocations
from .verification import (DocumentStatus, verify_renewal,
                           verify_revocations)


def _connect(path: Path) -> sqlite3.Connection:
    """Open an owner-only SQLite file without following filesystem links."""
    parent = path.parent.lstat()
    if (not stat.S_ISDIR(parent.st_mode) or parent.st_uid != os.getuid()
            or parent.st_mode & 0o077):
        raise ValueError("state directory must be private and owner-controlled")
    flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(path, flags, 0o600)
    except FileExistsError:
        pass
    else:
        os.close(fd)
    info = path.lstat()
    if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
            or info.st_uid != os.getuid() or info.st_mode & 0o077):
        raise ValueError("unsafe state file")
    db = sqlite3.connect(str(path), timeout=10, isolation_level=None)
    try:
        db.execute("PRAGMA journal_mode=DELETE")
        db.execute("PRAGMA busy_timeout=10000")
        db.execute("BEGIN IMMEDIATE")
        db.execute("CREATE TABLE IF NOT EXISTS counters ("
                   "scope TEXT PRIMARY KEY, sequence INTEGER NOT NULL, digest TEXT NOT NULL)")
        db.execute("CREATE TABLE IF NOT EXISTS snapshots ("
                   "scope TEXT PRIMARY KEY, document BLOB NOT NULL)")
    except BaseException:
        db.close()
        raise
    return db


def _save(db: sqlite3.Connection, scope: str, sequence: int,
          digest: str, document: bytes | None = None) -> bool:
    existing = db.execute("SELECT sequence, digest FROM counters WHERE scope=?",
                          (scope,)).fetchone()
    if existing is not None:
        old_sequence, old_digest = existing
        if sequence < old_sequence or (sequence == old_sequence and digest != old_digest):
            return False
        if sequence == old_sequence:
            return True
    db.execute("INSERT INTO counters(scope, sequence, digest) VALUES (?,?,?) "
               "ON CONFLICT(scope) DO UPDATE SET sequence=excluded.sequence, "
               "digest=excluded.digest", (scope, sequence, digest))
    if document is not None:
        db.execute("INSERT INTO snapshots(scope, document) VALUES (?,?) "
                   "ON CONFLICT(scope) DO UPDATE SET document=excluded.document",
                   (scope, document))
    return True


def import_revocations(path: Path, document: bytes,
                       trusted_keys: Mapping[str, bytes]) -> bool:
    """Verify and persist newest signed revocation snapshot atomically."""
    import hashlib

    verified = verify_revocations(document, trusted_keys)
    if not verified.authenticated or not isinstance(verified.document, SignedRevocations):
        return False
    db = None
    try:
        db = _connect(Path(path))
        ok = _save(db, "global-revocations", verified.document.payload.sequence,
                   hashlib.sha256(document).hexdigest(), document)
        db.execute("COMMIT" if ok else "ROLLBACK")
        return ok
    except (OSError, ValueError, sqlite3.Error):
        return False
    finally:
        if db is not None:
            db.close()


def import_renewal(path: Path, document: bytes, previous: bytes,
                   replacement: bytes, trusted_keys: Mapping[str, bytes]) -> bool:
    """Record a valid linked replacement, refusing lower revisions."""
    import hashlib

    verified = verify_renewal(document, previous, replacement, trusted_keys)
    if not verified.authenticated or not isinstance(verified.document, SignedRenewal):
        return False
    payload = verified.document.payload
    db = None
    try:
        db = _connect(Path(path))
        scope = "renewal:" + payload.license_id
        existing = db.execute("SELECT sequence, digest FROM counters WHERE scope=?",
                              (scope,)).fetchone()
        if existing is not None and payload.revision > existing[0]:
            # A new revision must continue exactly the currently accepted replacement.
            if existing[1] != payload.previous_sha256 or payload.revision != existing[0] + 1:
                db.execute("ROLLBACK")
                return False
        elif existing is None and payload.revision != 1:
            db.execute("ROLLBACK")
            return False
        ok = _save(db, scope, payload.revision, payload.replacement_sha256)
        db.execute("COMMIT" if ok else "ROLLBACK")
        return ok
    except (OSError, ValueError, sqlite3.Error):
        return False
    finally:
        if db is not None:
            db.close()


def read_revocation_snapshot(path: Path,
                             trusted_keys: Mapping[str, bytes]) -> bytes | None:
    """Read back signed newest known list; reject inconsistent local state."""
    db = None
    try:
        db = _connect(Path(path))
        item = db.execute("SELECT document FROM snapshots WHERE scope=?",
                          ("global-revocations",)).fetchone()
        counter = db.execute("SELECT sequence, digest FROM counters WHERE scope=?",
                             ("global-revocations",)).fetchone()
        if item is None or counter is None:
            db.execute("COMMIT")
            return None
        document = item[0]
        import hashlib
        verified = verify_revocations(document, trusted_keys)
        if (not verified.authenticated
                or not isinstance(verified.document, SignedRevocations)
                or verified.document.payload.sequence != counter[0]
                or hashlib.sha256(document).hexdigest() != counter[1]):
            raise ValueError("revocation state mismatch")
        db.execute("COMMIT")
        return document
    except (OSError, sqlite3.Error, ValueError) as exc:
        raise ValueError("untrusted revocation state") from exc
    finally:
        if db is not None:
            db.close()
