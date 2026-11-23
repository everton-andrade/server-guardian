"""Transactional local server-seat ledger; never an operational authorization.

A valid SG08 activation and signed license are mandatory for admission.  IDs
come from trusted Controller integration, never SSH or hardware probing.
"""

from __future__ import annotations

import os
import sqlite3
import stat
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Mapping

from ..activation.manager import ActivationStatus, check_stored_activation
from ..validation.policy import PolicyStatus, evaluate_license_policy

_SCHEMA_VERSION = "1"
_MAX_ACTIVE = 100_000


class RegistryStatus(str, Enum):
    """Stable admission outcomes (none authorizes privileged operations)."""

    REGISTERED = "registered"
    ALREADY_REGISTERED = "already_registered"
    REMOVED = "removed"
    ALREADY_REMOVED = "already_removed"
    INVALID_ACTIVATION = "invalid_activation"
    POLICY_REJECTED = "policy_rejected"
    INVALID_REQUEST = "invalid_request"
    STORAGE_ERROR = "storage_error"


@dataclass(frozen=True)
class RegistryResult:
    """Registration bookkeeping only, not permission to execute."""

    status: RegistryStatus
    active_count: int | None = None
    policy_status: PolicyStatus | None = None
    operation_permitted: bool = False


def _trusted_parent(path: Path) -> None:
    """Require caller-provisioned, owner-only, non-symlink storage directory."""
    parent = path.parent
    if path.name in ("", ".", ".."):
        raise ValueError("invalid database filename")
    info = parent.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid():
        raise ValueError("untrusted database directory")
    if info.st_mode & 0o077:
        raise ValueError("database directory must be private")


def _validate_db(path: Path) -> None:
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ValueError("database path is not a regular unlinked file")
    if info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise ValueError("unsafe database permissions or ownership")


def _create_db_file(path: Path) -> None:
    """Create with 0600 without changing process-wide umask."""
    flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(path, flags, 0o600)
    except FileExistsError:
        return
    else:
        os.close(fd)


def _connect(path: Path) -> sqlite3.Connection:
    _trusted_parent(path)
    _create_db_file(path)
    _validate_db(path)
    db = sqlite3.connect(str(path), timeout=10, isolation_level=None)
    try:
        db.execute("PRAGMA busy_timeout=10000")
        db.execute("PRAGMA journal_mode=DELETE")
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("BEGIN IMMEDIATE")
        db.execute("CREATE TABLE IF NOT EXISTS metadata (name TEXT PRIMARY KEY, value TEXT NOT NULL)")
        db.execute("CREATE TABLE IF NOT EXISTS seats ("
                   "server_id TEXT PRIMARY KEY, active INTEGER NOT NULL CHECK(active IN (0,1)))")
        db.execute("CREATE TABLE IF NOT EXISTS events ("
                   "seq INTEGER PRIMARY KEY AUTOINCREMENT, server_id TEXT NOT NULL, "
                   "action TEXT NOT NULL CHECK(action IN ('register','remove')))")
        return db
    except BaseException:
        db.close()
        raise


def _bind_scope(db: sqlite3.Connection, installation: str, license_id: str) -> None:
    expected = {"schema_version": _SCHEMA_VERSION,
                "installation_id": installation, "license_id": license_id}
    existing = dict(db.execute("SELECT name, value FROM metadata"))
    if not existing:
        db.executemany("INSERT INTO metadata (name, value) VALUES (?, ?)", expected.items())
    elif existing != expected:
        raise ValueError("registry scope mismatch")


def _active_ids(db: sqlite3.Connection) -> list[str]:
    rows = db.execute("SELECT server_id FROM seats WHERE active=1 ORDER BY server_id LIMIT ?",
                      (_MAX_ACTIVE + 1,)).fetchall()
    if len(rows) > _MAX_ACTIVE:
        raise ValueError("registry too large")
    return [row[0] for row in rows]


def _close(db: sqlite3.Connection, commit: bool) -> None:
    try:
        db.execute("COMMIT" if commit else "ROLLBACK")
    finally:
        db.close()


def register_server(
    database: Path,
    license_document: bytes,
    trusted_keys: Mapping[str, bytes],
    identity_path: Path,
    activation_path: Path,
    *,
    server_id: str,
    operation: str = "hardening",
    now: datetime | None = None,
) -> RegistryResult:
    """Admit one server seat atomically after activation and policy checks.

    The result does NOT authorize running the requested operation.  Callers
    must still use the separate M00 operational authorization mechanism.
    """
    activation = check_stored_activation(
        license_document, trusted_keys, identity_path, activation_path,
    )
    if activation.status is not ActivationStatus.VALID:
        return RegistryResult(RegistryStatus.INVALID_ACTIVATION)
    if activation.license_id is None or activation.installation_id is None:
        return RegistryResult(RegistryStatus.INVALID_ACTIVATION)

    db: sqlite3.Connection | None = None
    try:
        db = _connect(Path(database))
        _bind_scope(db, activation.installation_id, activation.license_id)
        active_ids = _active_ids(db)
        policy = evaluate_license_policy(
            license_document, trusted_keys, operation=operation,
            server_id=server_id, registered_server_ids=active_ids, now=now,
        )
        if policy.status is PolicyStatus.INVALID_REQUEST:
            result = RegistryResult(RegistryStatus.INVALID_REQUEST,
                                    len(active_ids), policy.status)
        elif policy.status is not PolicyStatus.PENDING_ACTIVATION:
            result = RegistryResult(RegistryStatus.POLICY_REJECTED,
                                    len(active_ids), policy.status)
        elif server_id in active_ids:
            result = RegistryResult(RegistryStatus.ALREADY_REGISTERED,
                                    len(active_ids), policy.status)
        else:
            db.execute("INSERT INTO seats(server_id, active) VALUES (?, 1) "
                       "ON CONFLICT(server_id) DO UPDATE SET active=1", (server_id,))
            db.execute("INSERT INTO events(server_id, action) VALUES (?, 'register')", (server_id,))
            result = RegistryResult(RegistryStatus.REGISTERED,
                                    len(active_ids) + 1, policy.status)
        _close(db, True)
        db = None
        return result
    except (OSError, ValueError, sqlite3.Error, TypeError):
        return RegistryResult(RegistryStatus.STORAGE_ERROR)
    finally:
        if db is not None:
            _close(db, False)


def remove_server(
    database: Path,
    *,
    license_id: str,
    installation_id: str,
    server_id: str,
) -> RegistryResult:
    """Release a seat even after license expiry, retaining the audit ledger.

    Identity and license scope are explicit; the trusted Controller adapter
    must establish their provenance before calling this local maintenance API.
    """
    # Reuse the same strict identifier validator used by the policy layer.
    from ..validation.policy import _server_count

    try:
        _server_count(server_id, [])
    except (TypeError, ValueError):
        return RegistryResult(RegistryStatus.INVALID_REQUEST)
    db: sqlite3.Connection | None = None
    try:
        db = _connect(Path(database))
        _bind_scope(db, installation_id, license_id)
        current = db.execute("SELECT active FROM seats WHERE server_id=?", (server_id,)).fetchone()
        if current is None or current[0] == 0:
            status = RegistryStatus.ALREADY_REMOVED
        else:
            db.execute("UPDATE seats SET active=0 WHERE server_id=?", (server_id,))
            db.execute("INSERT INTO events(server_id, action) VALUES (?, 'remove')", (server_id,))
            status = RegistryStatus.REMOVED
        count = len(_active_ids(db))
        _close(db, True)
        db = None
        return RegistryResult(status, count)
    except (OSError, ValueError, sqlite3.Error, TypeError):
        return RegistryResult(RegistryStatus.STORAGE_ERROR)
    finally:
        if db is not None:
            _close(db, False)


def list_registered_servers(
    database: Path, *, license_id: str, installation_id: str,
) -> tuple[str, ...]:
    """Read currently occupied seats; never query remote servers."""
    db: sqlite3.Connection | None = None
    try:
        db = _connect(Path(database))
        _bind_scope(db, installation_id, license_id)
        servers = tuple(_active_ids(db))
        _close(db, True)
        db = None
        return servers
    finally:
        if db is not None:
            _close(db, False)
