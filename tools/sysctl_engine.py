"""Durable runtime sysctl transactions with backup ownership."""
import json
import os
import re
import stat
import sqlite3

from control_catalog import load, digest
from p2_signed_policy import Denied, canonical


class Sysctl:
    def __init__(self, parameter):
        self.parts = parameter.split(".")

    def descriptor(self, write=False):
        parent = os.open("/proc/sys", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            for part in self.parts[:-1]:
                child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
                os.close(parent)
                parent = child
            return os.open(self.parts[-1], (os.O_WRONLY if write else os.O_RDONLY) | os.O_NOFOLLOW,
                           dir_fd=parent)
        finally:
            os.close(parent)

    def read(self):
        fd = self.descriptor()
        try:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_uid != 0:
                raise Denied("Unexpected sysctl object")
            value = os.read(fd, 33)
        finally:
            os.close(fd)
        if not re.fullmatch(rb"-?[0-9]{1,10}\n?", value):
            raise Denied("Parameter is not a supported scalar integer")
        number = int(value)
        if not -2147483648 <= number <= 2147483647:
            raise Denied("Parameter outside supported integer range")
        return number

    def write(self, value):
        fd = self.descriptor(write=True)
        try:
            body = str(value).encode() + b"\n"
            if os.write(fd, body) != len(body):
                raise OSError("Incomplete sysctl write")
        finally:
            os.close(fd)


class Transactions:
    def __init__(self, db):
        self.db = db
        db.execute("""CREATE TABLE IF NOT EXISTS control_changes
            (id TEXT PRIMARY KEY, parameter TEXT NOT NULL, declaration TEXT NOT NULL,
             binding TEXT NOT NULL, boot TEXT NOT NULL, original INTEGER NOT NULL, phase TEXT NOT NULL)""")
        db.execute("""CREATE TABLE IF NOT EXISTS control_events
            (sequence INTEGER PRIMARY KEY, transaction_id TEXT NOT NULL, receipt TEXT NOT NULL)""")
        db.commit()

    def row(self, tx):
        self.db.row_factory = sqlite3.Row
        row = self.db.execute("SELECT * FROM control_changes WHERE id=?", (tx,)).fetchone()
        return dict(row) if row else None

    def legacy_conflict(self, parameter, boot):
        if parameter != "fs.protected_hardlinks":
            return False
        exists = self.db.execute("SELECT 1 FROM sqlite_master WHERE name='changes'").fetchone()
        return bool(exists and self.db.execute(
            "SELECT 1 FROM changes WHERE boot=? AND phase IN ('preparing','applied','restoring')", (boot,)).fetchone())

    def execute(self, control, tx, binding, action, boot, io, expected=None):
        if action not in ("status","apply","rollback"):
            raise Denied("Unsupported transaction action")
        row = self.row(tx)
        if row and (row["binding"] != binding or json.loads(row["declaration"]) != control.declaration):
            raise Denied("Transaction binding mismatch")
        if row and (row["phase"] not in ("preparing","applied","compliant","restoring","restored")
                    or type(row["original"]) is not int
                    or not -2147483648 <= row["original"] <= 2147483647):
            raise Denied("Invalid transaction backup or phase")
        before = io.read()
        phase = row["phase"] if row else "unknown"
        original = row["original"] if row else before
        if action == "apply":
            if row:
                if row["boot"] != boot or phase not in ("applied", "compliant") or before != control.desired:
                    raise Denied("Inspect transaction before proceeding")
            else:
                if expected is not None and before != expected:
                    raise Denied("Initial value differs from approved plan")
                active = self.db.execute("""SELECT id FROM control_changes WHERE parameter=?
                    AND (boot=? OR json_extract(declaration,'$.scope')='persistent') AND phase IN ('preparing','applied','restoring')""",
                    (control.parameter, boot)).fetchone()
                if active or self.legacy_conflict(control.parameter, boot):
                    raise Denied("Resource owned by another transaction")
                phase = "compliant" if before == control.desired else "preparing"
                self.db.execute("INSERT INTO control_changes VALUES (?,?,?,?,?,?,?)",
                                (tx, control.parameter, canonical(control.declaration).decode(), binding, boot, before, phase))
                self.db.commit()
                if phase == "preparing":
                    io.write(control.desired)
                    if io.read() != control.desired:
                        raise Denied("Postcondition failed; recovery required")
                    phase = "applied"
                self.db.execute("UPDATE control_changes SET phase=? WHERE id=?", (phase, tx))
                self.db.commit()
        elif action == "rollback":
            if not row or row["boot"] != boot:
                raise Denied("No transaction on this boot")
            if before not in (original, control.desired):
                raise Denied("External change detected; inspect before recovery")
            if phase in ("preparing", "applied", "restoring"):
                self.db.execute("UPDATE control_changes SET phase='restoring' WHERE id=?", (tx,))
                self.db.commit()
                if before != original:
                    io.write(original)
                if io.read() != original:
                    raise Denied("Recovery pending")
                phase = "restored"
                self.db.execute("UPDATE control_changes SET phase=? WHERE id=?", (phase, tx))
                self.db.commit()
            elif before != original:
                raise Denied("Restored value changed outside transaction")
        after = io.read()
        if action == "rollback" and after != original:
            raise Denied("Restoration changed before receipt")
        if action == "apply" and after != control.desired:
            raise Denied("Value changed before receipt")
        return dict(value_before=before, value_after=after, backup=original if row or action=="apply" else None,
                    phase=phase, boot_id=boot, transaction_boot=row["boot"] if row else (boot if action=="apply" else None))

    def events(self, tx):
        return [json.loads(r[0]) for r in self.db.execute(
            "SELECT receipt FROM control_events WHERE transaction_id=? ORDER BY sequence", (tx,))]

    def save_receipt(self, tx, receipt):
        self.db.execute("INSERT INTO control_events(transaction_id,receipt) VALUES (?,?)",
                        (tx, json.dumps(receipt)))
        self.db.commit()
