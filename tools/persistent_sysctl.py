"""Durable sysctl files; cross-boot recovery restores configuration before reboot."""

import fnmatch
import json
import os
import stat
import uuid
from pathlib import Path

from p2_signed_policy import Denied, canonical
from control_catalog import digest


def checked_snapshot(value):
    if value is None:
        return None
    if (
        not isinstance(value, dict)
        or set(value) != {"body", "mode"}
        or type(value["body"]) is not str
        or len(value["body"].encode("utf-8")) > 32000
        or type(value["mode"]) is not int
        or not 0 <= value["mode"] <= 0o777
        or value["mode"] & 0o022
    ):
        raise Denied("Invalid persistent file backup")
    return value


class Configuration:
    def __init__(self, control, root=Path("/"), require_root=True):
        self.control, self.root, self.require_root = control, root, require_root
        self.directory = root / "etc/sysctl.d"
        self.name = "zzzz-server-guardian-" + control.id + ".conf"
        self.path = self.directory / self.name
        self.body = (
            "# Managed by Server Guardian\n"
            + control.parameter
            + " = "
            + str(control.desired)
            + "\n"
        )

    def read(self):
        try:
            fd = os.open(self.path, os.O_RDONLY | os.O_NOFOLLOW)
        except FileNotFoundError:
            return None
        try:
            info = os.fstat(fd)
            if (
                not stat.S_ISREG(info.st_mode)
                or info.st_size > 32000
                or info.st_mode & 0o7022
                or (self.require_root and (info.st_uid != 0 or info.st_gid != 0))
            ):
                raise Denied("Unsafe managed configuration")
            if os.listxattr(fd):
                raise Denied(
                    "Extended attributes require manual review before file replacement"
                )
            return checked_snapshot(
                dict(
                    body=os.read(fd, 32001).decode("utf-8"),
                    mode=stat.S_IMODE(info.st_mode),
                )
            )
        finally:
            os.close(fd)

    def replace(self, value):
        value = checked_snapshot(value)
        info = self.directory.lstat()
        if (
            not stat.S_ISDIR(info.st_mode)
            or info.st_mode & 0o7022
            or (self.require_root and info.st_uid != 0)
        ):
            raise Denied("Unsafe sysctl directory")
        parent = os.open(self.directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        name = ".sg-" + str(uuid.uuid4())
        try:
            if value is None:
                os.unlink(self.name, dir_fd=parent)
            else:
                fd = os.open(
                    name,
                    os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                    value["mode"],
                    dir_fd=parent,
                )
                try:
                    data = value["body"].encode()
                    with os.fdopen(fd, "wb", closefd=False) as stream:
                        stream.write(data)
                        stream.flush()
                        os.fchmod(fd, value["mode"])
                        os.fsync(fd)
                finally:
                    os.close(fd)
                os.replace(name, self.name, src_dir_fd=parent, dst_dir_fd=parent)
            os.fsync(parent)
        finally:
            try:
                os.unlink(name, dir_fd=parent)
            except FileNotFoundError:
                pass
            os.close(parent)

    def conflicts(self):
        # systemd-sysctl chooses the highest-priority directory per basename,
        # then processes basenames lexically. Unknown syntax is never executed.
        effective = {}
        for directory in (
            "lib/sysctl.d",
            "usr/lib/sysctl.d",
            "usr/local/lib/sysctl.d",
            "run/sysctl.d",
            "etc/sysctl.d",
        ):
            for path in sorted((self.root / directory).glob("*.conf")):
                effective[path.name] = path
        conflicts = []
        candidates = list(effective.items())
        legacy = self.root / "etc/sysctl.conf"
        if legacy.exists():
            candidates.append(("~legacy", legacy))
        for name, path in candidates:
            if path == self.path:
                continue
            if path.resolve() == Path("/dev/null"):
                continue
            if path.stat().st_size > 256000:
                raise Denied("Oversized sysctl configuration")
            for number, line in enumerate(path.read_text().splitlines(), 1):
                line = line.split("#", 1)[0].split(";", 1)[0].strip().lstrip("-")
                if not line:
                    continue
                if "=" not in line:
                    if name >= self.name:
                        raise Denied("Unresolved later sysctl syntax: " + str(path))
                    continue
                key, value = (part.strip() for part in line.split("=", 1))
                key = key.replace("/", ".")
                if fnmatch.fnmatchcase(self.control.parameter, key) and value != str(
                    self.control.desired
                ):
                    conflicts.append(
                        dict(
                            file=str(path),
                            line=number,
                            value=value,
                            blocking=name >= self.name,
                        )
                    )
        return conflicts


class PersistentTransactions:
    def __init__(self, transactions):
        self.txs = transactions
        self.db = transactions.db
        self.db.execute(
            """CREATE TABLE IF NOT EXISTS persistent_files
            (id TEXT PRIMARY KEY, original TEXT NOT NULL, installed TEXT NOT NULL,
             rollback_boot TEXT)"""
        )
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS persistent_observations (id TEXT PRIMARY KEY, control_hash TEXT NOT NULL, boot TEXT NOT NULL, file_hash TEXT NOT NULL)"
        )
        self.db.commit()

    def execute(
        self, control, tx, binding, action, boot, io, expected=None, config=None
    ):
        config = config or Configuration(control)
        row = self.txs.row(tx)
        if row and (
            row["binding"] != binding
            or json.loads(row["declaration"]) != control.declaration
        ):
            raise Denied("Transaction binding mismatch")
        if row and (
            row["phase"] not in ("preparing", "applied", "restoring", "restored")
            or type(row["original"]) is not int
            or not -2147483648 <= row["original"] <= 2147483647
        ):
            raise Denied("Invalid persistent backup or phase")
        file_row = self.db.execute(
            "SELECT * FROM persistent_files WHERE id=?", (tx,)
        ).fetchone()
        if file_row:
            checked_snapshot(json.loads(file_row["original"]))
            checked_snapshot(json.loads(file_row["installed"]))
        before = io.read()
        original = row["original"] if row else before
        phase = row["phase"] if row else "unknown"
        try:
            conflicts = config.conflicts()
        except (OSError, ValueError) as exc:
            if action == "apply":
                raise
            conflicts = [
                dict(file="unresolved", blocking=True, error=type(exc).__name__)
            ]
        installed = dict(body=config.body, mode=0o644)
        current_file_hash = digest(config.read())
        if action == "status" and row is None:
            self.db.execute(
                "INSERT OR IGNORE INTO persistent_observations VALUES (?,?,?,?)",
                (tx, control.hash, boot, current_file_hash),
            )
            self.db.commit()
        observation = self.db.execute(
            "SELECT * FROM persistent_observations WHERE id=?", (tx,)
        ).fetchone()

        if action == "apply" and row is None:
            if expected is None or before != expected:
                raise Denied("Initial value differs from approved plan")
            if any(c["blocking"] for c in conflicts):
                raise Denied("Later persistent configuration conflicts")
            active = self.db.execute(
                "SELECT declaration,boot FROM control_changes WHERE parameter=? AND phase IN ('preparing','applied','restoring')",
                (control.parameter,),
            ).fetchall()
            if any(
                json.loads(r[0])["scope"] == "persistent" or r[1] == boot
                for r in active
            ) or self.txs.legacy_conflict(control.parameter, boot):
                raise Denied("Resource owned by another transaction")
            snapshot = config.read()
            if observation and (
                observation["control_hash"] != control.hash
                or observation["boot"] != boot
                or observation["file_hash"] != current_file_hash
            ):
                raise Denied(
                    "Persistent file or boot changed after initial observation; create another plan"
                )
            if observation is None and snapshot is not None:
                raise Denied(
                    "Inspect existing configuration with status before approving replacement"
                )
            self.db.execute(
                "INSERT INTO control_changes VALUES (?,?,?,?,?,?,?)",
                (
                    tx,
                    control.parameter,
                    canonical(control.declaration).decode(),
                    binding,
                    boot,
                    before,
                    "preparing",
                ),
            )
            self.db.execute(
                "INSERT INTO persistent_files VALUES (?,?,?,NULL)",
                (tx, json.dumps(snapshot), json.dumps(installed)),
            )
            self.db.commit()
            if config.read() != snapshot:
                raise Denied("Configuration changed before installation")
            config.replace(installed)
            if io.read() != control.desired:
                io.write(control.desired)
            if io.read() != control.desired or config.read() != installed:
                raise Denied("Postcondition failed; recovery required")
            phase = "applied"
            self.db.execute(
                "UPDATE control_changes SET phase='applied' WHERE id=?", (tx,)
            )
            self.db.commit()
            row = self.txs.row(tx)
            file_row = self.db.execute(
                "SELECT * FROM persistent_files WHERE id=?", (tx,)
            ).fetchone()
        elif action == "apply":
            if (
                phase != "applied"
                or config.read() != installed
                or before != control.desired
            ):
                raise Denied("Inspect persistent transaction before proceeding")
        elif action == "rollback" and phase == "restored":
            if (
                not file_row
                or config.read() != json.loads(file_row["original"])
                or before != original
            ):
                raise Denied("Restored state changed externally")
        elif action == "rollback":
            if not row or not file_row:
                raise Denied("Persistent backup not found")
            snapshot = json.loads(file_row["original"])
            if config.read() not in (snapshot, installed):
                raise Denied("External configuration change; recovery refused")
            if row["boot"] == boot and before not in (original, control.desired):
                raise Denied("External runtime change; recovery refused")
            if phase not in ("restoring", "restored"):
                self.db.execute(
                    "UPDATE control_changes SET phase='restoring' WHERE id=?", (tx,)
                )
                self.db.execute(
                    "UPDATE persistent_files SET rollback_boot=? WHERE id=?", (boot, tx)
                )
                self.db.commit()
            if config.read() != snapshot:
                config.replace(snapshot)
            if row["boot"] == boot:
                if io.read() != original:
                    io.write(original)
                if io.read() != original:
                    raise Denied("Recovery pending")
                phase = "restored"
            else:
                phase = "restoring"
            self.db.execute(
                "UPDATE control_changes SET phase=? WHERE id=?", (phase, tx)
            )
            self.db.commit()
        if row and phase == "restoring":
            file_row = self.db.execute(
                "SELECT * FROM persistent_files WHERE id=?", (tx,)
            ).fetchone()
            if (
                file_row["rollback_boot"] != boot
                and config.read() == json.loads(file_row["original"])
                and io.read() == original
            ):
                phase = "restored"
                self.db.execute(
                    "UPDATE control_changes SET phase='restored' WHERE id=?", (tx,)
                )
                self.db.commit()
        owner = row
        if owner is None:
            for candidate in self.db.execute(
                "SELECT * FROM control_changes WHERE parameter=? AND phase='applied'",
                (control.parameter,),
            ):
                if json.loads(candidate["declaration"]) == control.declaration:
                    owner = dict(candidate)
                    break
        after = io.read()
        return dict(
            value_before=before,
            value_after=after,
            backup=original if row else None,
            phase=phase,
            boot_id=boot,
            transaction_boot=row["boot"] if row else None,
            persistence=dict(
                owner_id=owner["id"] if owner else None,
                owner_boot=owner["boot"] if owner else None,
                file=str(config.path),
                current_file_sha256=digest(config.read()),
                file_matches=config.read() == installed,
                original_sha256=(
                    digest(json.loads(file_row["original"])) if file_row else None
                ),
                installed_sha256=digest(installed),
                verified_after_reboot=bool(
                    owner
                    and owner["boot"] != boot
                    and owner["phase"] == "applied"
                    and after == control.desired
                    and config.read() == installed
                    and not any(c["blocking"] for c in conflicts)
                ),
                restoration_verified_after_reboot=bool(
                    row
                    and row["boot"] != boot
                    and phase == "restored"
                    and after == original
                    and file_row
                    and config.read() == json.loads(file_row["original"])
                ),
                configuration_restored=bool(
                    file_row and config.read() == json.loads(file_row["original"])
                ),
                reboot_required=phase == "restoring",
                conflicts=conflicts,
            ),
        )
