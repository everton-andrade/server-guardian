"""Explicit transactions and forward-only, checksum-verified migrations."""

import hashlib
from contextlib import contextmanager
from pathlib import Path

import psycopg
from psycopg.rows import dict_row


class Database:
    def __init__(self, dsn):
        self.dsn = dsn

    @contextmanager
    def transaction(self):
        with psycopg.connect(
            self.dsn,
            row_factory=dict_row,
            connect_timeout=5,
            options="-c statement_timeout=10000 -c lock_timeout=5000",
        ) as conn:
            yield conn

    def migrate(self):
        files = sorted((Path(__file__).parent / "migrations").glob("*.sql"))
        with self.transaction() as conn:
            conn.execute("SELECT pg_advisory_xact_lock(727024)")
            conn.execute(
                "CREATE TABLE IF NOT EXISTS schema_migrations "
                "(name text PRIMARY KEY, sha256 text NOT NULL)"
            )
            applied = {
                r["name"]: r["sha256"]
                for r in conn.execute("SELECT * FROM schema_migrations").fetchall()
            }
            expected = {
                p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in files
            }
            if any(
                name not in expected or expected[name] != digest
                for name, digest in applied.items()
            ):
                raise RuntimeError(
                    "Unknown or modified migration; manual review required"
                )
            for path in files:
                if path.name not in applied:
                    conn.execute(path.read_text())
                    conn.execute(
                        "INSERT INTO schema_migrations VALUES (%s,%s)",
                        (path.name, expected[path.name]),
                    )
