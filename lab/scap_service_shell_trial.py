#!/usr/bin/env python3
"""Lab-only service account login restriction; PostgreSQL UID/data owner preserved."""
import argparse, fcntl, json, os, pwd, subprocess
from pathlib import Path

STATE = Path("/var/lib/sg-scap-postgres-shell")


def account():
    p = pwd.getpwnam("postgres")
    return dict(
        name=p.pw_name,
        uid=p.pw_uid,
        gid=p.pw_gid,
        home=p.pw_dir,
        gecos=p.pw_gecos,
        shell=p.pw_shell,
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
    expected = j["before"] if restored else dict(j["before"], shell="/usr/sbin/nologin")
    if account() != expected:
        raise ValueError("Service account changed externally")
    return dict(
        status="restored_verified" if restored else "verified",
        account=expected,
        boot_id=Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
    )


def apply():
    if (STATE / "journal.json").exists():
        return verify(json.loads((STATE / "journal.json").read_text()))
    before = account()
    if not 0 < before["uid"] < 1000 or before["shell"] not in ["/bin/bash", "/bin/sh"]:
        raise ValueError("Unqualified service account baseline")
    j = dict(phase="prepared", before=before)
    save(j)
    subprocess.run(["usermod", "--shell", "/usr/sbin/nologin", "postgres"], check=True)
    j["phase"] = "applied"
    save(j)
    return verify(j)


def rollback(j):
    if account() not in [j["before"], dict(j["before"], shell="/usr/sbin/nologin")]:
        raise ValueError("Foreign account edit")
    subprocess.run(["usermod", "--shell", j["before"]["shell"], "postgres"], check=True)
    j["phase"] = "restored"
    save(j)
    return verify(j, True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--lab", required=True, action="store_true")
    p.add_argument("action", choices=["apply", "verify", "rollback"])
    a = p.parse_args()
    if os.geteuid() != 0:
        raise SystemExit("Root lab operator only")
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
