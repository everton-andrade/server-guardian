"""Native passwd/PAM acceptance with an ephemeral account; never print secrets."""

import argparse
import errno
import fcntl
import hashlib
import json
import os
from pathlib import Path
import pty
import pwd
import re
import secrets
import select
import subprocess
import termios
import time

from .private_journal import save
from .rocky_password_trial import require_lab

STATE = Path("/var/lib/sg-rocky-password-acceptance")
USER = "sg-password-trial"
ACCOUNTS = ("passwd", "shadow", "group", "gshadow")


def account_hashes():
    return {name: hashlib.sha256((Path("/etc") / name).read_bytes()).hexdigest() for name in ACCOUNTS}


def other_credentials():
    body = b"\n".join(line for line in Path("/etc/shadow").read_bytes().splitlines()
                      if not line.startswith(USER.encode() + b":"))
    return hashlib.sha256(body).hexdigest()


def password_hash():
    return next(line.split(":")[1] for line in Path("/etc/shadow").read_text().splitlines()
                if line.startswith(USER + ":"))


def change_password(secret, old_secret=None, as_user=False):
    master, slave = pty.openpty()
    attributes = termios.tcgetattr(slave)
    attributes[3] &= ~(termios.ECHO | termios.ECHONL)
    termios.tcsetattr(slave, termios.TCSANOW, attributes)
    argv = ["runuser", "-u", USER, "--", "passwd"] if as_user else ["passwd", USER]
    process = subprocess.Popen(argv, stdin=slave, stdout=slave, stderr=slave,
                               start_new_session=True, env=dict(os.environ, LC_ALL="C"))
    os.close(slave)
    buffer = b""
    prompts = 0
    bad_password = False
    deadline = time.monotonic() + 60
    try:
        while time.monotonic() < deadline:
            if not select.select([master], [], [], 0.2)[0]:
                if process.poll() is not None:
                    break
                continue
            try:
                data = os.read(master, 4096)
            except OSError as error:
                if error.errno == errno.EIO:
                    break
                raise
            if not data:
                break
            buffer += data
            bad_password |= b"BAD PASSWORD" in buffer
            match = re.search(rb"(?i)(?:\(?(?P<old>current|old)\)?|new|retype new)(?: unix)? password:\s*", buffer)
            if match:
                prompts += 1
                if prompts > 8:
                    raise RuntimeError("Unexpected PAM retry count")
                reply = old_secret if match.group("old") else secret
                if reply is None:
                    raise RuntimeError("Unexpected current-password prompt")
                os.write(master, reply.encode() + b"\n")
                buffer = buffer[match.end():]
        else:
            raise TimeoutError("Native passwd/PAM deadline exceeded")
        code = process.wait(timeout=10)
        return dict(accepted=code == 0, quality_rejection=bad_password, prompts=prompts)
    finally:
        os.close(master)
        if process.poll() is None:
            process.kill()
            process.wait(timeout=10)


def strong_password(old_secret=None, as_user=False):
    for _ in range(5):
        secret = "A7!z" + secrets.token_hex(10) + "X9#"
        if change_password(secret, old_secret=old_secret, as_user=as_user)["accepted"]:
            return secret
    raise RuntimeError("Adequate generated password was not accepted by native PAM")


def load():
    record = json.loads((STATE / "journal.json").read_text())
    user = pwd.getpwnam(USER)
    if user.pw_uid != record["uid"] or user.pw_gid != record["gid"] or user.pw_shell != "/sbin/nologin":
        raise ValueError("Test account identity drift; refusing changes")
    return record


def baseline():
    if (STATE / "journal.json").exists():
        raise ValueError("Baseline already exists; no account reuse")
    try:
        pwd.getpwnam(USER)
    except KeyError:
        pass
    else:
        raise ValueError("Reserved account already exists; never take it over")
    record = dict(schema_version=1, before_accounts=account_hashes(), others=other_credentials())
    gid = pwd.getpwnam("nobody").pw_gid
    created = subprocess.run(["useradd", "--system", "-M", "-N", "--no-log-init", "-g", str(gid),
                              "-s", "/sbin/nologin", USER],
                             capture_output=True, text=True)
    if created.returncode:
        raise RuntimeError("Lab account creation failed: " + created.stderr.strip())
    user = pwd.getpwnam(USER)
    record.update(uid=user.pw_uid, gid=user.pw_gid)
    save(STATE, record)
    strong_password()
    result = change_password("A7!" + secrets.token_hex(4) + "z")
    if not result["accepted"]:
        raise RuntimeError("Native baseline is already stricter; no policy downgrade allowed")
    if other_credentials() != record["others"]:
        raise RuntimeError("Existing account credential drift")
    return dict(status="passed", below_new_minimum_accepted_before_trial=True,
                existing_credentials_unchanged=True)


def enforced():
    record = load()
    before = password_hash()
    result = change_password("A7!" + secrets.token_hex(4) + "z")
    if result["accepted"] or not result["quality_rejection"] or password_hash() != before:
        raise RuntimeError("Password below minimum was not rejected without mutation")
    current = strong_password()
    if password_hash() == before or other_credentials() != record["others"]:
        raise RuntimeError("Strong password acceptance or existing credential integrity failed")
    before_user_change = password_hash()
    weak = change_password("A7!" + secrets.token_hex(4) + "z", old_secret=current, as_user=True)
    if weak["accepted"] or not weak["quality_rejection"] or password_hash() != before_user_change:
        raise RuntimeError("Non-root PAM password rejection failed")
    strong_password(old_secret=current, as_user=True)
    if password_hash() == before_user_change or other_credentials() != record["others"]:
        raise RuntimeError("Non-root PAM password change failed")
    return dict(status="passed", below_minimum_rejected_by_native_pam=True,
                rejection_preserved_password=True, adequate_password_accepted=True,
                non_root_below_minimum_rejected=True, non_root_adequate_password_accepted=True,
                existing_credentials_unchanged=True)


def restored():
    record = load()
    if not change_password("A7!" + secrets.token_hex(4) + "z")["accepted"]:
        raise RuntimeError("Native password behavior was not restored")
    if other_credentials() != record["others"]:
        raise RuntimeError("Existing credential drift")
    return dict(status="passed", baseline_password_behavior_restored=True,
                existing_credentials_unchanged=True)


def cleanup():
    record = load()
    subprocess.run(["userdel", USER], check=True, capture_output=True)
    if account_hashes() != record["before_accounts"]:
        raise RuntimeError("Account database bytes differ after test-account removal")
    return dict(status="passed", test_account_removed=True, account_databases_restored_exactly=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lab", action="store_true")
    parser.add_argument("action", choices=["baseline", "enforced", "restored", "cleanup"])
    args = parser.parse_args()
    require_lab(args.lab)
    STATE.mkdir(mode=0o700, exist_ok=True)
    if STATE.is_symlink() or STATE.stat().st_uid != 0 or STATE.stat().st_mode & 0o077:
        raise ValueError("Private root-owned probe state required")
    fd = os.open(STATE / "lock", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        result = globals()[args.action]()
        result.update(boot_id=Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
                      scope="Native passwd/PAM, lab account only; no secret or shadow hash exported")
        print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
