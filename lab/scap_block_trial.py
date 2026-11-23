#!/usr/bin/env python3
"""Reviewed VM-only block; not a Controller/broker executor. Run as root --lab."""
import argparse, base64, fcntl, hashlib, json, os, stat, subprocess, tempfile
from pathlib import Path

STATE = Path("/var/lib/sg-scap-block")
SYSCTL = {
    "kernel.randomize_va_space": 2,
    "net.ipv4.conf.all.accept_source_route": 0,
    "net.ipv4.conf.default.accept_source_route": 0,
    "net.ipv4.conf.all.secure_redirects": 0,
    "net.ipv4.conf.default.secure_redirects": 0,
    "net.ipv4.conf.all.rp_filter": 1,
    "net.ipv4.conf.default.rp_filter": 1,
    "net.ipv4.conf.default.send_redirects": 0,
    "net.ipv4.icmp_echo_ignore_broadcasts": 1,
    "net.ipv4.icmp_ignore_bogus_error_responses": 1,
    "net.ipv4.tcp_syncookies": 1,
    "net.ipv4.ip_forward": 0,
    "net.ipv6.conf.all.forwarding": 0,
    "net.ipv6.conf.all.accept_source_route": 0,
    "net.ipv6.conf.default.accept_source_route": 0,
}
MODULES = ["cramfs", "freevxfs", "hfs", "hfsplus", "jffs2"]


def run(*args):
    return subprocess.check_output(args, text=True).strip()


def metadata(p):
    if not p.exists():
        return None
    st = p.stat()
    return dict(
        mode=stat.S_IMODE(st.st_mode),
        uid=st.st_uid,
        gid=st.st_gid,
        xattrs={
            k: base64.b64encode(os.getxattr(p, k)).decode() for k in os.listxattr(p)
        },
    )


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else None


def save(doc):
    p = STATE / "journal.json"
    t = p.with_suffix(".tmp")
    t.write_text(json.dumps(doc, indent=2))
    os.chmod(t, 0o600)
    with t.open("rb") as f:
        os.fsync(f.fileno())
    os.replace(t, p)
    fd = os.open(STATE, os.O_DIRECTORY)
    os.fsync(fd)
    os.close(fd)


def body_configs():
    files = {
        "/etc/sysctl.d/zzzzzz-sg-scap.conf": (
            "".join(f"{k} = {v}\n" for k, v in SYSCTL.items()),
            0o644,
        ),
        "/etc/modprobe.d/sg-scap-filesystems.conf": (
            "".join(f"install {m} /bin/false\nblacklist {m}\n" for m in MODULES),
            0o644,
        ),
        "/etc/systemd/journald.conf.d/zz-sg-scap.conf": (
            "[Journal]\nStorage=persistent\nCompress=yes\nForwardToSyslog=no\nSystemMaxUse=200M\nRuntimeMaxUse=50M\nMaxRetentionSec=1month\n",
            0o644,
        ),
        "/etc/sudoers.d/90-sg-scap-log": (
            'Defaults logfile="/var/log/sudo.log"\n',
            0o440,
        ),
        "/etc/ssh/sshd_config.d/00-sg-scap.conf": (
            "PermitRootLogin no\nHostbasedAuthentication no\nPermitEmptyPasswords no\nIgnoreRhosts yes\nPermitUserEnvironment no\nLoginGraceTime 60\nLogLevel INFO\nMaxStartups 10:30:60\nClientAliveInterval 300\nClientAliveCountMax 0\n",
            0o600,
        ),
        "/etc/profile.d/90-sg-scap.sh": (
            "umask 027\ncase $- in *i*) TMOUT=900; readonly TMOUT; export TMOUT;; esac\n",
            0o644,
        ),
    }
    p = Path("/etc/fstab")
    text = p.read_text()
    if any(
        line.strip()
        and not line.lstrip().startswith("#")
        and len(line.split()) > 1
        and line.split()[1] == "/dev/shm"
        for line in text.splitlines()
    ):
        raise ValueError("Existing /dev/shm declaration requires individual review")
    files["/etc/fstab"] = (
        text.rstrip()
        + "\n# Guardian reviewed SCAP lab block\ntmpfs /dev/shm tmpfs defaults,nodev,nosuid,noexec 0 0\n",
        stat.S_IMODE(p.stat().st_mode),
    )
    p = Path("/etc/bash.bashrc")
    files[str(p)] = (
        p.read_text() + "\n# Guardian SCAP lab interactive defaults\numask 027\n",
        stat.S_IMODE(p.stat().st_mode),
    )
    return files


def write(p, body, mode):
    fd, name = tempfile.mkstemp(dir=p.parent, prefix=".sg-scap-")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(body.encode())
            f.flush()
            os.fsync(f.fileno())
        os.chmod(name, mode)
        os.chown(name, 0, 0)
        os.replace(name, p)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def verify(j, restored=False):
    for item in j["files"]:
        p = Path(item["path"])
        expected = item["before"] if restored else item["after"]
        if p.is_symlink():
            raise ValueError("Symlink drift: " + str(p))
        expected_meta = item["before_meta"] if restored else item["after_meta"]
        if metadata(p) != expected_meta:
            raise ValueError("Metadata verification failed: " + str(p))
        if sha(p) != expected:
            raise ValueError("File verification failed: " + str(p))
    for key, value in (j["runtime"] if restored else SYSCTL).items():
        if int(run("sysctl", "-n", key)) != value:
            raise ValueError("Runtime mismatch: " + key)
    if not restored:
        options = set(
            run("findmnt", "-T", "/dev/shm", "-n", "-o", "OPTIONS").split(",")
        )
        if not {"nodev", "nosuid", "noexec"} <= options:
            raise ValueError("SHM protections missing")
    if restored:
        if set(
            run("findmnt", "-T", "/dev/shm", "-n", "-o", "OPTIONS").split(",")
        ) != set(j["shm"].split(",")):
            raise ValueError("Original SHM options not restored")
    else:
        effective = dict(
            line.split(None, 1)
            for line in run("sshd", "-T").splitlines()
            if " " in line
        )
        for key, value in {
            "permitrootlogin": "no",
            "hostbasedauthentication": "no",
            "permitemptypasswords": "no",
            "ignorerhosts": "yes",
            "permituserenvironment": "no",
        }.items():
            if effective.get(key) != value:
                raise ValueError("SSH effective setting mismatch: " + key)
    run("visudo", "-cf", "/etc/sudoers")
    run("sshd", "-t")
    return dict(
        status="verified",
        restored=restored,
        boot_id=Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
        files=len(j["files"]),
        sysctls=len(SYSCTL),
    )


def require_shm_baseline(options):
    flags = set(options.split(","))
    if "noexec" in flags or not {"nosuid", "nodev", "rw"} <= flags:
        raise ValueError(
            "Unqualified initial SHM flags; refuse changing preexisting protection"
        )


def apply():
    if (STATE / "journal.json").exists():
        j = json.loads((STATE / "journal.json").read_text())
        if j["phase"] == "applied":
            return verify(j)
        raise ValueError("Existing operation; review/recover before applying")
    for module in MODULES:
        if Path("/sys/module/" + module).exists():
            raise ValueError("Module already loaded: " + module)
    # Refuse overlap with the signed control family.
    for p in Path("/etc/sysctl.d").glob("zzzz-server-guardian-*.conf"):
        for key in SYSCTL:
            if key in p.read_text():
                raise ValueError("Owned broker policy overlap: " + key)
    files = body_configs()
    j = dict(
        phase="prepared",
        files=[],
        runtime={k: int(run("sysctl", "-n", k)) for k in SYSCTL},
        shm=run("findmnt", "-T", "/dev/shm", "-n", "-o", "OPTIONS"),
        created_dirs=[],
    )
    require_shm_baseline(j["shm"])
    for i, (name, (body, mode)) in enumerate(files.items()):
        p = Path(name)
        if p.is_symlink() or (p.exists() and not p.is_file()):
            raise ValueError("Unsupported target: " + name)
        before = sha(p)
        backup = STATE / ("backup-" + str(i))
        if p.exists():
            subprocess.run(["cp", "-a", "--", str(p), str(backup)], check=True)
            with backup.open("rb") as f:
                os.fsync(f.fileno())
        if not p.parent.exists():
            j["created_dirs"].append(str(p.parent))
        j["files"].append(
            dict(
                path=name,
                before=before,
                before_meta=metadata(p),
                after_meta=dict(mode=mode, uid=0, gid=0, xattrs={}),
                backup=str(backup),
                after=hashlib.sha256(body.encode()).hexdigest(),
                mode=mode,
            )
        )
    save(j)
    for name, (body, mode) in files.items():
        p = Path(name)
        p.parent.mkdir(parents=True, exist_ok=True)
        write(p, body, mode)
    run("sshd", "-t")
    run("visudo", "-cf", "/etc/sudoers")
    run("findmnt", "--verify", "--tab-file", "/etc/fstab")
    for k, v in SYSCTL.items():
        run("sysctl", "-q", "-w", f"{k}={v}")
    run("systemctl", "daemon-reload")
    run("mount", "-o", "remount,nodev,nosuid,noexec", "/dev/shm")
    run("systemctl", "restart", "systemd-journald")
    run("systemctl", "reload", "ssh")
    j["phase"] = "applied"
    save(j)
    return verify(j)


def rollback(j):
    # Review all file drift before restoring anything; never overwrite external changes.
    for item in j["files"]:
        if Path(item["path"]).is_symlink() or sha(Path(item["path"])) not in {
            item["before"],
            item["after"],
        }:
            raise ValueError("External edit: " + item["path"])
    for item in j["files"]:
        if metadata(Path(item["path"])) not in [
            item["before_meta"],
            item["after_meta"],
        ]:
            raise ValueError("External metadata edit: " + item["path"])
    for item in reversed(j["files"]):
        p = Path(item["path"])
        if item["before"] is None:
            p.unlink(missing_ok=True)
        else:
            subprocess.run(["cp", "-a", "--", item["backup"], str(p)], check=True)
    for key, value in j["runtime"].items():
        run("sysctl", "-q", "-w", f"{key}={value}")
    run("systemctl", "daemon-reload")
    run("mount", "-o", "remount,exec,nodev,nosuid", "/dev/shm")
    run("systemctl", "restart", "systemd-journald")
    run("sshd", "-t")
    run("systemctl", "reload", "ssh")
    j["phase"] = "restored"
    save(j)
    return verify(j, True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--lab", action="store_true", required=True)
    p.add_argument("action", choices=["apply", "verify", "rollback"])
    a = p.parse_args()
    if os.geteuid() != 0:
        raise SystemExit("Root lab administrator required; not a broker operation")
    STATE.mkdir(mode=0o700, parents=True, exist_ok=True)
    if STATE.is_symlink() or STATE.stat().st_uid != 0 or STATE.stat().st_mode & 0o077:
        raise SystemExit("Unsafe state directory")
    with (STATE / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if a.action == "apply":
            result = apply()
        else:
            j = json.loads((STATE / "journal.json").read_text())
            result = (
                rollback(j)
                if a.action == "rollback"
                else verify(j, j["phase"] == "restored")
            )
        print(json.dumps(result))
