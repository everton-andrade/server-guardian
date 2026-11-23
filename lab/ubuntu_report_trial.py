"""Continue a reviewed Lynis report on disposable Ubuntu 24.04 only.

Experimental maintainer tool, outside the Controller/Agent privilege boundary.
Packages, service activation and databases are not rolled back by this module.
"""

import argparse
import json
import os
from pathlib import Path
import re
import stat
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lab import ubuntu_profile_trial as files

STATE = Path("/var/lib/sg-ubuntu-report-trial")
SANDBOX = """[Service]
CapabilityBoundingSet=
PrivateDevices=yes
ProtectKernelTunables=yes
ProtectKernelModules=yes
ProtectControlGroups=yes
ProtectKernelLogs=yes
ProtectClock=yes
RestrictSUIDSGID=yes
RestrictRealtime=yes
LockPersonality=yes
RestrictAddressFamilies=AF_UNIX AF_INET AF_INET6
SystemCallArchitectures=native
UMask=0077
"""
BANNER = "Authorized access only. Unauthorized use is prohibited. Activity may be monitored and logged.\n"
FILE_STEPS = {
    "BOOT-5264": {
        "/etc/systemd/system/" + service + ".service.d/sg-sandbox.conf": SANDBOX
        for service in ("sg-reference-api", "sg-reference-provider")
    },
    "BANN-7126": {"/etc/issue": BANNER},
    "BANN-7130": {
        "/etc/issue.net": BANNER,
        "/etc/ssh/sshd_config.d/01-sg-banner.conf": "Banner /etc/issue.net\n",
    },
    "ACCT-9628": {
        "/etc/audit/rules.d/sg-observe.rules": """-w /etc/passwd -p wa -k sg_identity
-w /etc/group -p wa -k sg_identity
-w /etc/shadow -p wa -k sg_identity
-w /etc/ssh -p wa -k sg_ssh
"""
    },
}
FILE_STEPS["FINT-4350"] = {
    "/etc/aide/sg-aide.conf": """database_in=file:/var/lib/aide/sg.db.gz
database_out=file:/var/lib/aide/sg.db.new.gz
gzip_dbout=yes
report_url=stdout
SG = p+i+n+u+g+s+m+c+sha256
/etc SG
/usr/bin SG
/usr/sbin SG
/opt/server-guardian-hardlinks SG
/opt/server-guardian-reference SG
""",
    "/etc/systemd/system/sg-aide-check.service": """[Unit]
Description=Guardian lab critical file integrity check
[Service]
Type=oneshot
ExecStart=/usr/bin/aide --config=/etc/aide/sg-aide.conf --check
Nice=10
IOSchedulingClass=idle
""",
    "/etc/systemd/system/sg-aide-check.timer": """[Unit]
Description=Daily Guardian lab integrity check
[Timer]
OnCalendar=daily
RandomizedDelaySec=30m
Persistent=true
[Install]
WantedBy=timers.target
""",
}
FILE_STEPS["HRDN-7230"] = {
    "/etc/systemd/system/sg-rkhunter-check.service": """[Unit]
Description=Guardian lab rootkit indicators check
[Service]
Type=oneshot
ExecStart=/usr/bin/rkhunter --check --sk --nocolors --cronjob
Nice=10
IOSchedulingClass=idle
""",
    "/etc/systemd/system/sg-rkhunter-check.timer": """[Unit]
Description=Weekly Guardian lab rootkit indicators check
[Timer]
OnCalendar=weekly
RandomizedDelaySec=1h
Persistent=true
[Install]
WantedBy=timers.target
""",
}

FILE_STEPS["KRNL-6000"] = {
    "/etc/sysctl.d/99-sg-report.conf": """# Disposable single-interface server profile; no forwarding/routing workload.
dev.tty.ldisc_autoload=0
kernel.core_uses_pid=1
net.core.bpf_jit_harden=2
net.ipv4.conf.all.accept_redirects=0
net.ipv4.conf.default.accept_redirects=0
net.ipv4.conf.all.log_martians=1
net.ipv4.conf.default.log_martians=1
net.ipv4.conf.all.send_redirects=0
net.ipv4.conf.default.accept_source_route=0
net.ipv6.conf.all.accept_redirects=0
net.ipv6.conf.default.accept_redirects=0
""",
}

FILE_STEPS["ACCT-BOOT"] = {
    "/etc/default/grub.d/60-sg-audit.cfg": 'GRUB_CMDLINE_LINUX="$GRUB_CMDLINE_LINUX audit=1"\n',
}

FILE_STEPS["ACCT-BACKLOG"] = {
    "/etc/default/grub.d/61-sg-audit-backlog.cfg": 'GRUB_CMDLINE_LINUX="$GRUB_CMDLINE_LINUX audit_backlog_limit=8192"\n',
}

FILE_STEPS["FINT-4315"] = {
    "/etc/aide/aide.conf": FILE_STEPS["FINT-4350"]["/etc/aide/sg-aide.conf"],
    "/etc/aide/sg-aide.conf": "@@include /etc/aide/aide.conf\n",
}

MODE_STEPS = {
    "DBS-1828": {
        "/etc/postgresql/16/main/" + name: 0o640
        for name in ("start.conf", "pg_ctl.conf", "postgresql.conf")
    },
    "FILE-7524": {
        "/etc/ssh/sshd_config": 0o600,
        **{
            "/etc/cron." + period: 0o700
            for period in ("d", "daily", "hourly", "weekly", "monthly")
        },
    },
    "HOME-9304": {"/var/lib/postgresql": 0o750},
}

MODE_STEPS["FILE-7524-CRONTAB"] = {"/etc/crontab": 0o600}
MODE_STEPS["HRDN-7222"] = {"/usr/bin/x86_64-linux-gnu-as": 0o700}


def shell_setting(path, key, value, quoted=True):
    text = path.read_text()
    text = re.sub(r"^\s*" + re.escape(key) + r"=.*\n?", "", text, flags=re.M)
    return (
        text.rstrip()
        + "\n"
        + key
        + "="
        + ('"' + value + '"' if quoted else value)
        + "\n"
    )


class PermissionTrial:
    """Journal permission changes without following links or overwriting drift."""

    def __init__(self, state):
        self.state = state

    def execute(self, step, targets, rollback=False):
        self.state.mkdir(mode=0o700, parents=True, exist_ok=True)
        journal = self.state / (step + ".json")
        if journal.exists():
            records = json.loads(journal.read_text())
        elif rollback:
            raise ValueError("Missing permission journal")
        else:
            records = []
            for name, mode in targets.items():
                path = Path(name)
                if path.is_symlink() or any(p.is_symlink() for p in path.parents):
                    raise ValueError("Symlink refused")
                if not path.exists():
                    continue
                st = path.stat()
                if not (stat.S_ISREG(st.st_mode) or stat.S_ISDIR(st.st_mode)):
                    raise ValueError("Unsupported inode")
                if os.listxattr(path):
                    raise ValueError("ACL/xattrs require a complete metadata executor")
                records.append(
                    dict(
                        path=name,
                        before=stat.S_IMODE(st.st_mode),
                        after=mode,
                        uid=st.st_uid,
                        gid=st.st_gid,
                        dev=st.st_dev,
                        ino=st.st_ino,
                    )
                )
            files.atomic(journal, json.dumps(records).encode(), 0o600)
        for record in records:
            path = Path(record["path"])
            if any(p.is_symlink() for p in path.parents):
                raise ValueError("Parent symlink refused")
            fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            try:
                st = os.fstat(fd)
                if (
                    (st.st_dev, st.st_ino, st.st_uid, st.st_gid)
                    != (record["dev"], record["ino"], record["uid"], record["gid"])
                    or stat.S_IMODE(st.st_mode)
                    not in (record["before"], record["after"])
                    or os.listxattr(fd)
                ):
                    raise ValueError("Metadata drift; refusing permission change")
                os.fchmod(fd, record["before"] if rollback else record["after"])
                os.fsync(fd)
            finally:
                os.close(fd)
        return [
            dict(path=r["path"], mode=oct(Path(r["path"]).stat().st_mode & 0o7777))
            for r in records
        ]


def run(step, rollback):
    if step in MODE_STEPS:
        print(
            json.dumps(
                dict(
                    step=step,
                    rollback=rollback,
                    files=PermissionTrial(STATE).execute(
                        step, MODE_STEPS[step], rollback
                    ),
                )
            )
        )
        return
    declarations = dict(FILE_STEPS)
    if step in ("PKGS-7370", "PKGS-7370-COMPAT"):
        path = Path("/etc/default/debsums")
        declarations[step] = {
            str(path): shell_setting(
                path, "CRON_CHECK", "daily", quoted=step != "PKGS-7370-COMPAT"
            )
        }
    elif step == "ACCT-9626":
        path = Path("/etc/default/sysstat")
        declarations[step] = {str(path): shell_setting(path, "ENABLED", "true")}
    if not rollback:
        for name in declarations[step]:
            parent = Path(name).parent
            if parent.is_symlink():
                raise ValueError("Parent symlink refused")
            parent.mkdir(mode=0o755, parents=True, exist_ok=True)
    files.STATE = STATE
    files.STEPS = declarations
    files.execute(step, rollback)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lab", action="store_true", required=True)
    parser.add_argument(
        "step",
        choices=list(FILE_STEPS)
        + list(MODE_STEPS)
        + ["PKGS-7370", "PKGS-7370-COMPAT", "ACCT-9626"],
    )
    parser.add_argument("--rollback", action="store_true")
    args = parser.parse_args()
    if (
        os.geteuid() != 0
        or 'VERSION_ID="24.04"' not in Path("/etc/os-release").read_text()
    ):
        raise SystemExit("Disposable Ubuntu 24.04 VM as root required")
    import fcntl

    STATE.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (STATE / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        run(args.step, args.rollback)
