"""Local-root startup of already approved, still-owned persistent policies."""

import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from control_catalog import load, digest
from persistent_sysctl import Configuration
from sysctl_engine import Sysctl
from p2_signed_policy import Denied, _policy
from p2_execution_receipts import _signed_document

SCHEMA = "sg.controls.boot.v1"


def enforce(state):
    if os.geteuid() != 0:
        raise Denied("Boot enforcement is a local-root operation")
    from control_broker import locked

    boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    records = []
    with locked(state) as txs:
        policy = _policy(state, require_root=True)
        txs.db.row_factory = sqlite3.Row
        rows = txs.db.execute(
            "SELECT * FROM control_changes WHERE phase='applied'"
        ).fetchall()
        for row in rows:
            declaration = json.loads(row["declaration"])
            if declaration["scope"] != "persistent":
                continue
            control = load(declaration)
            result = dict(
                phase="boot_failed",
                error=None,
                value_before=None,
                value_after=None,
                file_sha256=None,
            )
            try:
                config = Configuration(control)
                expected = dict(body=config.body, mode=0o644)
                current = config.read()
                if current != expected:
                    raise Denied("Managed file changed; startup will not overwrite it")
                io = Sysctl(control.parameter)
                result["value_before"] = io.read()
                if result["value_before"] != control.desired:
                    io.write(control.desired)
                result["value_after"] = io.read()
                if result["value_after"] != control.desired:
                    raise Denied("Startup postcondition failed")
                result.update(phase="boot_applied", file_sha256=digest(current))
            except (OSError, ValueError) as exc:
                result["error"] = type(exc).__name__ + ": " + str(exc)
            receipt = _signed_document(
                state,
                dict(
                    schema=SCHEMA,
                    server_id=policy["server_id"],
                    transaction_id=row["id"],
                    control=control.declaration,
                    boot_id=boot,
                    actor_uid=0,
                    time=datetime.now(timezone.utc).isoformat(),
                    result=result,
                ),
                require_root=True,
            )
            txs.save_receipt(row["id"], receipt)
            records.append(receipt)
    return dict(
        records=records,
        failed=any(r["result"]["phase"] == "boot_failed" for r in records),
    )
