"""Explicit migration and credential bootstrap. Secrets never go to stdout."""

import argparse
import hashlib
import json
import os
import secrets
import stat
from pathlib import Path
from uuid import uuid4

from .db import Database


def bootstrap(database, path):
    database.migrate()
    if not path.exists():
        with database.transaction() as conn:
            if conn.execute("SELECT 1 FROM tenants LIMIT 1").fetchone():
                raise RuntimeError(
                    "Existing tenants require their original credentials file"
                )
        data = {
            name: dict(id=str(uuid4()), token=secrets.token_urlsafe(32))
            for name in ("alpha", "beta")
        }
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "w") as stream:
            json.dump(data, stream)
            stream.flush()
            os.fsync(stream.fileno())
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_mode & 0o077:
            raise RuntimeError("Credentials must be a private regular file (0600)")
        raw = stream.read(8193)
    if len(raw) > 8192:
        raise RuntimeError("Credentials file too large")
    data = json.loads(raw)
    with database.transaction() as conn:
        for name, value in data.items():
            hashed = hashlib.sha256(value["token"].encode()).hexdigest()
            old = conn.execute(
                "SELECT * FROM tenants WHERE id=%s", (value["id"],)
            ).fetchone()
            if old and (old["key_hash"] != hashed or old["name"] != name):
                raise RuntimeError(
                    "Existing tenant differs; refusing implicit credential rotation"
                )
            conn.execute(
                "INSERT INTO tenants VALUES (%s,%s,%s) ON CONFLICT (id) DO NOTHING",
                (value["id"], name, hashed),
            )
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["migrate", "bootstrap"])
    parser.add_argument("--credentials", type=Path)
    args = parser.parse_args()
    db = Database(os.environ["SG_DEMO_DATABASE_URL"])
    if args.action == "bootstrap":
        if args.credentials is None:
            parser.error("--credentials is required")
        bootstrap(db, args.credentials)
    else:
        db.migrate()
    print(args.action + ": OK (no secrets printed)")


if __name__ == "__main__":
    main()
