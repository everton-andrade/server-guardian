"""Disposable Rocky lab only: one password-quality drop-in, native PAM preserved."""

import argparse
import base64
import fcntl
import hashlib
import json
import os
from pathlib import Path
import platform
import stat
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from sysctl_selinux import label_temporary, verify_attributes
from .private_journal import save

STATE = Path("/var/lib/sg-rocky-password-trial")
TARGET = "etc/security/pwquality.conf.d/99-server-guardian-rocky.conf"
SETTINGS = {
    "minlen": "15", "minclass": "4", "dcredit": "0", "ucredit": "0",
    "lcredit": "0", "ocredit": "0", "maxrepeat": "3", "maxsequence": "3",
    "dictcheck": "1", "enforcing": "1", "enforce_for_root": None,
}
BODY = "# Server Guardian: disposable Rocky password trial\n" + "".join(
    key + (" = " + value if value is not None else "") + "\n"
    for key, value in SETTINGS.items()
)


def command(*args):
    return subprocess.check_output(args, text=True, timeout=30).strip()


def require_lab(lab):
    release = platform.freedesktop_os_release()
    if not lab or os.geteuid() != 0 or (release.get("ID"), release.get("VERSION_ID")) != ("rocky", "10.3"):
        raise ValueError("Root disposable Rocky 10.3 VM and --lab required")
    if command("getenforce") != "Enforcing" or command("update-crypto-policies", "--show") != "DEFAULT":
        raise ValueError("SELinux Enforcing and crypto-policy DEFAULT required")


def fingerprint(path):
    info = path.lstat()
    result = dict(mode=stat.S_IMODE(info.st_mode), uid=info.st_uid, gid=info.st_gid,
                  xattrs={k: base64.b64encode(os.getxattr(path, k, follow_symlinks=False)).decode()
                          for k in os.listxattr(path, follow_symlinks=False)})
    if stat.S_ISLNK(info.st_mode):
        result["link"] = os.readlink(path)
    elif stat.S_ISREG(info.st_mode):
        result["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    elif not stat.S_ISDIR(info.st_mode):
        raise ValueError("Unexpected special file: " + str(path))
    return result


def safe_parent(path, boundary=Path("/")):
    if boundary not in [path, *path.parents]:
        raise ValueError("Directory outside filesystem boundary")
    for parent in [path, *path.parents]:
        info = parent.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid not in {0, os.geteuid()} or info.st_mode & 0o022:
            raise ValueError("Unsafe directory: " + str(parent))
        if parent == boundary:
            break


def validate_policy(text):
    for line in text.splitlines():
        line = line.split("#", 1)[0].strip()
        keys = line.split("=", 1)[0].strip().split()
        if line and not keys:
            raise ValueError("Malformed existing password policy")
        if keys and keys[0] in SETTINGS:
            raise ValueError("Existing password policy requires review; never weaken or overwrite it")


class PasswordTrial:
    def __init__(self, root=Path("/"), state=STATE):
        self.root, self.state = Path(root), Path(state)
        self.path = self.root / TARGET

    def profile(self):
        command("authselect", "check")
        profile = command("authselect", "current", "--raw")
        if not profile.split() or profile.split()[0] != "local":
            raise ValueError("Only the native local authselect profile is qualified; custom/SSSD/AD require review")
        safe_parent(self.root / "etc/pam.d", self.root)
        passwd = self.root / "etc/pam.d/passwd"
        if (passwd.is_symlink() or not passwd.is_file() or passwd.stat().st_uid != os.geteuid()
                or passwd.stat().st_mode & 0o022):
            raise ValueError("Unsafe passwd PAM service")
        stack = [line.split("#", 1)[0].split() for line in passwd.read_text().splitlines()]
        stack = [line for line in stack if line and line[0] in {"password", "-password"}]
        if not stack or stack[0] != ["password", "substack", "system-auth"]:
            raise ValueError("Native passwd must first use the authselect password substack")
        for name in ("system-auth", "password-auth"):
            link = self.root / "etc/pam.d" / name
            expected = self.root / "etc/authselect" / name
            safe_parent(expected.parent, self.root)
            if (not link.is_symlink() or link.resolve() != expected
                    or expected.is_symlink() or not expected.is_file()
                    or expected.stat().st_uid != os.geteuid() or expected.stat().st_mode & 0o022):
                raise ValueError("Unexpected authselect PAM target")
            lines = [line.split("#", 1)[0].split() for line in link.read_text().splitlines()]
            quality = [line for line in lines if "pam_pwquality.so" in line]
            if len(quality) != 1 or quality[0] != ["password", "requisite", "pam_pwquality.so"]:
                raise ValueError("PAM quality module or options require review")
        return profile

    def watched(self):
        paths = [self.root / "etc/security/pwquality.conf", self.path.parent]
        paths += list(self.path.parent.glob("*.conf"))
        paths += [self.root / "etc/authselect"] + list((self.root / "etc/authselect").rglob("*"))
        paths += [self.root / "etc/pam.d" / name for name in ("system-auth", "password-auth", "postlogin", "passwd")]
        return {str(p.relative_to(self.root)): fingerprint(p) for p in sorted(set(paths)) if p != self.path}

    def plan(self):
        safe_parent(self.path.parent, self.root)
        if self.path.exists() or self.path.is_symlink():
            raise ValueError("Reserved drop-in already exists; no replacement authorized")
        profile = self.profile()
        for path in [self.root / "etc/security/pwquality.conf", *self.path.parent.glob("*.conf")]:
            if path.is_symlink() or not path.is_file() or path.stat().st_uid != os.geteuid() or path.stat().st_mode & 0o022:
                raise ValueError("Unsafe password configuration")
            validate_policy(path.read_text())
        return dict(schema_version=1, phase="prepared", target=TARGET, profile=profile,
                    body_sha256=hashlib.sha256(BODY.encode()).hexdigest(), watched=self.watched(),
                    impact=dict(password_changes=True, existing_passwords_modified=False,
                                authselect_templates_changed=False, lockout_policy_changed=False,
                                ssh_password_authentication_changed=False))

    def load(self):
        journal = self.state / "journal.json"
        info = journal.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid() or info.st_mode & 0o077:
            raise ValueError("Unsafe private journal")
        record = json.loads(journal.read_text())
        if (record.get("schema_version") != 1 or record.get("target") != TARGET
                or record.get("body_sha256") != hashlib.sha256(BODY.encode()).hexdigest()
                or record.get("phase") not in {"prepared", "applied", "restored"}):
            raise ValueError("Invalid password trial journal")
        return record

    def unchanged(self, record):
        if self.profile() != record["profile"] or self.watched() != record["watched"]:
            raise ValueError("External PAM/authselect/password-policy drift; refusing mutation")

    def owned(self):
        safe_parent(self.path.parent, self.root)
        if self.path.is_symlink() or not self.path.is_file():
            raise ValueError("Managed drop-in missing or linked")
        info = self.path.stat()
        if info.st_uid != os.geteuid() or info.st_gid != os.getegid() or stat.S_IMODE(info.st_mode) != 0o644 or self.path.read_text() != BODY:
            raise ValueError("Managed drop-in drift")
        fd = os.open(self.path, os.O_RDONLY | os.O_NOFOLLOW)
        try:
            verify_attributes(fd, self.path)
        finally:
            os.close(fd)

    def create(self):
        fd, name = tempfile.mkstemp(prefix=".sg-password-", dir=self.path.parent)
        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(BODY.encode())
                stream.flush()
                os.fchmod(stream.fileno(), 0o644)
                label_temporary(stream.fileno(), self.path)
                os.fsync(stream.fileno())
            # Atomic creation refuses a file that appeared after the plan.
            os.link(name, self.path, follow_symlinks=False)
            self.sync_parent()
        finally:
            Path(name).unlink(missing_ok=True)

    def sync_parent(self):
        fd = os.open(self.path.parent, os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)

    def verify(self, restored=False):
        record = self.load()
        self.unchanged(record)
        if restored:
            if record["phase"] != "restored" or self.path.exists() or self.path.is_symlink():
                raise ValueError("Drop-in restoration incomplete")
        else:
            if record["phase"] != "applied":
                raise ValueError("Interrupted operation requires rollback")
            self.owned()
            if fingerprint(self.path) != record["installed"]:
                raise ValueError("Installed metadata drift")
        return dict(status="restored_verified" if restored else "verified", phase=record["phase"],
                    boot_id=(self.root / "proc/sys/kernel/random/boot_id").read_text().strip(),
                    impact=record["impact"], profile=record["profile"], production_authorized=False)

    def apply(self):
        if (self.state / "journal.json").exists():
            return self.verify()
        record = self.plan()
        save(self.state, record)
        self.unchanged(record)
        self.create()
        self.owned()
        record.update(phase="applied", installed=fingerprint(self.path))
        save(self.state, record)
        return self.verify()

    def rollback(self):
        record = self.load()
        self.unchanged(record)
        if self.path.exists() or self.path.is_symlink():
            self.owned()
            if "installed" in record and fingerprint(self.path) != record["installed"]:
                raise ValueError("Installed metadata drift")
            self.path.unlink()
            self.sync_parent()
        record["phase"] = "restored"
        save(self.state, record)
        return self.verify(restored=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lab", action="store_true")
    parser.add_argument("action", choices=["plan", "apply", "verify", "rollback", "verify-restored"])
    args = parser.parse_args()
    require_lab(args.lab)
    trial = PasswordTrial()
    STATE.mkdir(mode=0o700, exist_ok=True)
    safe_parent(STATE)
    if STATE.stat().st_mode & 0o077:
        raise ValueError("Private journal directory required")
    lockfd = os.open(STATE / "lock", os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    with os.fdopen(lockfd, "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if args.action == "plan":
            result = trial.plan()
        elif args.action == "verify-restored":
            result = trial.verify(restored=True)
        else:
            result = getattr(trial, args.action)()
        print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
