#!/usr/bin/env python3
"""Lab-only metadata tightening; never restore or truncate log contents."""
import argparse, fcntl, json, os, stat, hashlib, base64
from pathlib import Path

STATE = Path("/var/lib/sg-scap-log-modes")
ROOT = Path("/var/log")
SKIP = {"wtmp", "btmp", "lastlog", "faillog", "tallylog"}


def open_log(path):
    return os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)


def info(fd):
    s = os.fstat(fd)
    if not stat.S_ISREG(s.st_mode):
        raise ValueError("Not regular log file")
    return dict(
        dev=s.st_dev,
        inode=s.st_ino,
        uid=s.st_uid,
        gid=s.st_gid,
        mode=stat.S_IMODE(s.st_mode),
        acl="system.posix_acl_access" in os.listxattr(fd),
        xattrs=hashlib.sha256(
            json.dumps(
                {
                    k: base64.b64encode(os.getxattr(fd, k)).decode()
                    for k in os.listxattr(fd)
                },
                sort_keys=True,
            ).encode()
        ).hexdigest(),
    )


def save(j):
    p = STATE / "journal.json"
    tmp = STATE / "journal.tmp"
    tmp.write_text(json.dumps(j, indent=2))
    os.chmod(tmp, 0o600)
    with tmp.open("rb") as f:
        os.fsync(f.fileno())
    os.replace(tmp, p)
    fd = os.open(STATE, os.O_DIRECTORY)
    os.fsync(fd)
    os.close(fd)


def verify(j, restored=False):
    for e in j["files"]:
        fd = open_log(e["path"])
        try:
            expected = dict(
                e["before"], mode=e["before"]["mode"] if restored else e["after_mode"]
            )
            if info(fd) != expected:
                raise ValueError("Rotation or metadata drift: " + e["path"])
        finally:
            os.close(fd)
    return dict(
        status="restored_verified" if restored else "verified",
        files=len(j["files"]),
        boot_id=Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
        contents="never modified",
    )


def apply():
    if (STATE / "journal.json").exists():
        return verify(json.loads((STATE / "journal.json").read_text()))
    j = dict(files=[], skipped=[], phase="prepared")
    for p in sorted(ROOT.rglob("*")):
        if (
            p.is_symlink()
            or not p.is_file()
            or p.name in SKIP
            or "journal" in p.parts
            or "private" in p.parts
        ):
            continue
        fd = open_log(p)
        try:
            before = info(fd)
            if before["acl"]:
                j["skipped"].append(
                    dict(path=str(p), reason="Existing ACL requires workload review")
                )
                continue
            if not before["mode"] & 0o007:
                continue
            if before["mode"] & 0o020:
                j["skipped"].append(
                    dict(
                        path=str(p),
                        reason="Existing group writer requires workload review",
                    )
                )
                continue
            j["files"].append(
                dict(path=str(p), before=before, after_mode=before["mode"] & ~0o007)
            )
        finally:
            os.close(fd)
    save(j)
    for e in j["files"]:
        fd = open_log(e["path"])
        try:
            if info(fd) != e["before"]:
                raise ValueError("Concurrent log rotation")
            os.fchmod(fd, e["after_mode"])
            os.fsync(fd)
        finally:
            os.close(fd)
    j["phase"] = "applied"
    save(j)
    return verify(j)


def rollback(j):
    for e in j["files"]:
        fd = open_log(e["path"])
        try:
            if info(fd) not in [e["before"], dict(e["before"], mode=e["after_mode"])]:
                raise ValueError("Foreign change during recovery: " + e["path"])
        finally:
            os.close(fd)
    for e in j["files"]:
        fd = open_log(e["path"])
        try:
            os.fchmod(fd, e["before"]["mode"])
            os.fsync(fd)
        finally:
            os.close(fd)
    j["phase"] = "restored"
    save(j)
    return verify(j, True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--lab", required=True, action="store_true")
    p.add_argument("action", choices=["apply", "verify", "rollback"])
    a = p.parse_args()
    if os.geteuid() != 0:
        raise SystemExit("Root laboratory only")
    STATE.mkdir(mode=0o700, exist_ok=True)
    if STATE.is_symlink() or STATE.stat().st_uid != 0 or STATE.stat().st_mode & 0o077:
        raise SystemExit("Unsafe journal")
    with (STATE / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if a.action == "apply":
            d = apply()
        else:
            j = json.loads((STATE / "journal.json").read_text())
            d = (
                rollback(j)
                if a.action == "rollback"
                else verify(j, j["phase"] == "restored")
            )
        print(json.dumps(d))
