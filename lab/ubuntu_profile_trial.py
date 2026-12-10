"""Root-only Ubuntu/Debian lab experiment; historical entry point retained.

Apply one reviewed file change at a time; retain original bytes/mode/ownership,
refuse symlinks and external drift. The maintainer must hold a VM snapshot.
"""

import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
import errno

if __package__:
    from .platforms import require_trial_platform
else:
    from platforms import require_trial_platform

STATE = Path("/var/lib/sg-ubuntu-profile-trial")
STEPS = {
    "KRNL-5820": {
        "/etc/security/limits.d/99-sg-core.conf": "* soft core 0\n* hard core 0\nroot soft core 0\nroot hard core 0\n"
    },
    "AUTH-9262": {
        "/etc/security/pwquality.conf.d/99-sg-profile.conf": "minlen = 14\nenforce_for_root\n"
    },
    "AUTH-9286": {"/etc/login.defs": {"PASS_MIN_DAYS": "1", "PASS_MAX_DAYS": "365"}},
    "AUTH-9328": {"/etc/login.defs": {"UMASK": "027"}},
    "USB-1000": {
        "/etc/modprobe.d/sg-usb-storage.conf": "install usb-storage /bin/false\nblacklist usb-storage\n"
    },
    "NETW-3200": {
        "/etc/modprobe.d/sg-unused-protocols.conf": "".join(
            "install " + p + " /bin/false\nblacklist " + p + "\n"
            for p in ("dccp", "sctp", "rds", "tipc")
        )
    },
    "SSH-7408": {
        "/etc/ssh/sshd_config.d/00-sg-profile.conf": "LogLevel VERBOSE\nMaxAuthTries 3\nX11Forwarding no\nAllowAgentForwarding no\nAllowTcpForwarding local\nTCPKeepAlive no\nClientAliveInterval 300\nClientAliveCountMax 2\nMaxSessions 2\n"
    },
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def atomic(path, data, mode, uid=0, gid=0):
    fd, name = tempfile.mkstemp(dir=path.parent, prefix=".sg-trial-")
    try:
        with os.fdopen(fd, "wb") as stream:
            os.fchmod(stream.fileno(), mode)
            os.fchown(stream.fileno(), uid, gid)
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, path)
        d = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(d)
        finally:
            os.close(d)
    finally:
        Path(name).unlink(missing_ok=True)


def content(original, change):
    if isinstance(change, str):
        return change.encode()
    text = original.decode()
    for key, value in change.items():
        text = re.sub(r"^\s*" + re.escape(key) + r"\s+[^\n]*\n?", "", text, flags=re.M)
        text = text.rstrip() + "\n" + key + " " + value + "\n"
    return text.encode()


def missing_parents(path):
    missing = []
    for parent in path.parents:
        if parent.exists():
            break
        missing.append(parent)
    return missing


def execute(step, rollback=False):
    STATE.mkdir(mode=0o700, exist_ok=True)
    journal = STATE / (step + ".json")
    if journal.exists():
        record = json.loads(journal.read_text())
    elif rollback:
        raise ValueError("No journal")
    else:
        record = []
        for name, change in STEPS[step].items():
            path = Path(name)
            if path.is_symlink() or any(p.is_symlink() for p in path.parents):
                raise ValueError("Symlink refused")
            before = path.read_bytes() if path.exists() else b""
            st = path.stat() if path.exists() else None
            record.append(
                dict(
                    path=name,
                    exists=st is not None,
                    before=base64.b64encode(before).decode(),
                    after=base64.b64encode(content(before, change)).decode(),
                    mode=st.st_mode & 0o777 if st else 0o644,
                    uid=st.st_uid if st else 0,
                    gid=st.st_gid if st else 0,
                    created_dirs=[str(p) for p in missing_parents(path)],
                )
            )
        atomic(journal, json.dumps(record).encode(), 0o600)
    for entry in record:
        path = Path(entry["path"])
        if path.is_symlink() or any(p.is_symlink() for p in path.parents):
            raise ValueError("Symlink refused")
        before, after = (base64.b64decode(entry[k]) for k in ("before", "after"))
        current = path.read_bytes() if path.exists() else b""
        if current not in (before, after):
            raise ValueError("External drift; refusing overwrite: " + str(path))
        if rollback and not entry["exists"]:
            path.unlink(missing_ok=True)
        else:
            if not rollback:
                created = missing_parents(path)
                path.parent.mkdir(mode=0o755, parents=True, exist_ok=True)
                for parent in created:
                    parent.chmod(0o755)
            atomic(
                path,
                before if rollback else after,
                entry["mode"],
                entry["uid"],
                entry["gid"],
            )
        if rollback:
            for parent in entry.get("created_dirs", []):
                try:
                    Path(parent).rmdir()
                except FileNotFoundError:
                    pass
                except OSError as exc:
                    if exc.errno not in {errno.ENOTEMPTY, errno.EEXIST}:
                        raise
    print(
        json.dumps(
            dict(
                step=step,
                operation="rollback" if rollback else "apply",
                files=[
                    dict(
                        path=e["path"],
                        sha256=(
                            sha(Path(e["path"]).read_bytes())
                            if Path(e["path"]).exists()
                            else None
                        ),
                    )
                    for e in record
                ],
            )
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=STEPS)
    parser.add_argument("--rollback", action="store_true")
    args = parser.parse_args()
    require_trial_platform()
    import fcntl

    STATE.mkdir(mode=0o700, exist_ok=True)
    with (STATE / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        execute(args.step, args.rollback)
