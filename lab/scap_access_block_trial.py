#!/usr/bin/env python3
"""VM-only access/password/firewall block. Requires baseline snapshot and root --lab."""
import argparse, fcntl, hashlib, json, os, subprocess, grp
from pathlib import Path

if __package__:
    from .private_journal import save as save_journal
else:
    from private_journal import save as save_journal

if __package__:
    from .scap_block_trial import metadata, sha, write, run
else:
    from scap_block_trial import metadata, sha, write, run

STATE = Path("/var/lib/sg-scap-access")
NFT = """#!/usr/sbin/nft -f
flush ruleset
table inet filter {
 chain input {
  type filter hook input priority 0; policy drop;
  iifname "lo" accept
  iifname != "lo" ip saddr 127.0.0.0/8 drop
  iifname != "lo" ip6 saddr ::1 drop
  ct state established,related accept
  ct state invalid drop
  ip protocol icmp accept
  meta l4proto ipv6-icmp accept
  ip saddr 10.0.2.2 tcp dport 22 ct state new accept
  udp sport 67 udp dport 68 accept
  udp sport 547 udp dport 546 accept
 }
 chain forward { type filter hook forward priority 0; policy drop; }
 chain output {
  type filter hook output priority 0; policy drop;
  oifname "lo" accept
  ct state established,related accept
  ip protocol icmp accept
  meta l4proto ipv6-icmp accept
  tcp dport {22,53,80,443} accept
  udp dport {53,67,123,547} accept
  ip daddr 10.0.2.2 tcp dport 18880 accept
 }
}
"""
CRYPTO = """Ciphers chacha20-poly1305@openssh.com,aes128-ctr,aes192-ctr,aes256-ctr,aes128-gcm@openssh.com,aes256-gcm@openssh.com
MACs hmac-sha2-512-etm@openssh.com,hmac-sha2-256-etm@openssh.com,hmac-sha2-512,hmac-sha2-256
KexAlgorithms sntrup761x25519-sha512@openssh.com,curve25519-sha256,curve25519-sha256@libssh.org,ecdh-sha2-nistp256,ecdh-sha2-nistp384,ecdh-sha2-nistp521,diffie-hellman-group-exchange-sha256,diffie-hellman-group16-sha512,diffie-hellman-group18-sha512,diffie-hellman-group14-sha256
"""
PW = {
    "minlen": "15",
    "minclass": "4",
    "dcredit": "-1",
    "ucredit": "-1",
    "lcredit": "-1",
    "ocredit": "-1",
    "difok": "2",
    "maxrepeat": "3",
    "maxsequence": "3",
    "dictcheck": "1",
    "enforcing": "1",
}


def nft_state():
    d = json.loads(run("nft", "-j", "list", "ruleset"))

    def clean(x):
        if isinstance(x, dict):
            return {
                k: clean(v) for k, v in x.items() if k not in {"handle", "metainfo"}
            }
        if isinstance(x, list):
            return [
                clean(v) for v in x if not (isinstance(v, dict) and "metainfo" in v)
            ]
        return x

    return clean(d)


def save(j):
    save_journal(STATE, j)


def configs():
    body = Path("/etc/security/pwquality.conf").read_text()
    lines = []
    for line in body.splitlines():
        key = line.strip().split("=", 1)[0].strip()
        if not line.lstrip().startswith("#") and (
            key in PW or key == "enforce_for_root"
        ):
            continue
        lines.append(line)
    body = (
        "\n".join(lines)
        + "\n"
        + "".join(f"{k} = {v}\n" for k, v in PW.items())
        + "enforce_for_root\n"
    )
    files = {
        "/etc/nftables.conf": (NFT, 0o600),
        "/etc/ssh/sshd_config.d/00-sg-crypto.conf": (CRYPTO, 0o600),
        "/etc/security/pwquality.conf": (body, 0o644),
    }
    for p in Path("/etc/ssh/sshd_config.d").glob("*.conf"):
        if p.is_symlink() or p.stat().st_uid != 0:
            raise ValueError("SSH dropin requires ownership review")
        if str(p) not in files:
            files[str(p)] = (p.read_text(), 0o600)
    # Keep access for existing cron users. at is deliberately root-only in this lab.
    users = {"root"}
    folder = Path("/var/spool/cron/crontabs")
    if folder.exists():
        users.update(p.name for p in folder.iterdir() if p.is_file())
    for path, body in [
        ("/etc/cron.allow", "\n".join(sorted(users)) + "\n"),
        ("/etc/at.allow", "root\n"),
    ]:
        if Path(path).exists():
            raise ValueError("Existing scheduling access policy needs review")
        files[path] = (body, 0o640 if path == "/etc/cron.allow" else 0o600)
    return files


def verify(j):
    for f in j["files"]:
        p = Path(f["path"])
        if p.is_symlink() or sha(p) != f["after"] or metadata(p) != f["after_meta"]:
            raise ValueError("Config drift: " + str(p))
    if nft_state() != j["nft_after"]:
        raise ValueError("Live firewall drift")
    run("sshd", "-t")
    run("systemctl", "is-active", "nftables")
    run("systemctl", "is-enabled", "nftables")
    return dict(
        status="verified",
        boot_id=Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
        files=len(j["files"]),
        firewall="input/forward/output default drop; reviewed lab allowlist",
    )


def apply():
    if (STATE / "journal.json").exists():
        return verify(json.loads((STATE / "journal.json").read_text()))
    if nft_state().get("nftables"):
        raise ValueError("Existing firewall cannot be overwritten")
    if "via 10.0.2.2 " not in run("ip", "-4", "route"):
        raise ValueError("This allowlist is lab-NAT-specific")
    files = configs()
    j = dict(
        phase="prepared",
        files=[],
        enabled=subprocess.run(
            ["systemctl", "is-enabled", "nftables"], capture_output=True, text=True
        ).stdout.strip(),
        active=subprocess.run(
            ["systemctl", "is-active", "nftables"], capture_output=True, text=True
        ).stdout.strip(),
    )
    for i, (path, (body, mode)) in enumerate(files.items()):
        p = Path(path)
        if p.is_symlink() or (p.exists() and not p.is_file()):
            raise ValueError("Invalid target " + path)
        backup = STATE / ("backup-" + str(i))
        oldmeta = metadata(p)
        if p.exists():
            subprocess.run(["cp", "-a", "--", path, str(backup)], check=True)
            with backup.open("rb") as f:
                os.fsync(f.fileno())
        j["files"].append(
            dict(
                path=path,
                before=sha(p),
                before_meta=oldmeta,
                after=hashlib.sha256(body.encode()).hexdigest(),
                after_meta=dict(
                    mode=mode,
                    uid=0,
                    gid=(
                        grp.getgrnam("crontab").gr_gid
                        if path == "/etc/cron.allow"
                        else 0
                    ),
                    xattrs={},
                ),
                backup=str(backup),
            )
        )
    save(j)
    for path, (body, mode) in files.items():
        write(Path(path), body, mode)
        if path == "/etc/cron.allow":
            os.chown(path, 0, grp.getgrnam("crontab").gr_gid)
    run("sshd", "-t")
    run("nft", "-c", "-f", "/etc/nftables.conf")
    run("systemctl", "reload", "ssh")
    run("nft", "-f", "/etc/nftables.conf")
    run("systemctl", "enable", "nftables")
    run("systemctl", "start", "nftables")
    j["nft_after"] = nft_state()
    j["phase"] = "applied"
    save(j)
    return verify(j)


def verify_restored(j):
    for f in j["files"]:
        p = Path(f["path"])
        if p.is_symlink() or sha(p) != f["before"] or metadata(p) != f["before_meta"]:
            raise ValueError("Restoration drift after boot: " + str(p))
    if nft_state().get("nftables"):
        raise ValueError("Firewall was not restored empty")
    for command, key in [("is-enabled", "enabled"), ("is-active", "active")]:
        actual = subprocess.run(
            ["systemctl", command, "nftables"], capture_output=True, text=True
        ).stdout.strip()
        if actual != j[key]:
            raise ValueError("Service restoration drift: " + key)
    return dict(
        status="restored_verified",
        boot_id=Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
        files=len(j["files"]),
    )


def rollback(j):
    if "nft_after" in j and nft_state() != j["nft_after"]:
        raise ValueError("External firewall edit")
    for f in j["files"]:
        p = Path(f["path"])
        if (
            p.is_symlink()
            or sha(p) not in {f["before"], f["after"]}
            or metadata(p) not in [f["before_meta"], f["after_meta"]]
        ):
            raise ValueError("External file edit " + str(p))
    run("systemctl", "stop", "nftables")
    run("nft", "flush", "ruleset")
    if j["enabled"] == "enabled":
        run("systemctl", "enable", "nftables")
    else:
        run("systemctl", "disable", "nftables")
    for f in reversed(j["files"]):
        p = Path(f["path"])
        if f["before"] is None:
            p.unlink(missing_ok=True)
        else:
            subprocess.run(["cp", "-a", "--", f["backup"], str(p)], check=True)
    run("sshd", "-t")
    run("systemctl", "reload", "ssh")
    if j["active"] == "active":
        run("systemctl", "start", "nftables")
    for f in j["files"]:
        if (
            sha(Path(f["path"])) != f["before"]
            or metadata(Path(f["path"])) != f["before_meta"]
        ):
            raise ValueError("Restoration failed")
    if nft_state().get("nftables"):
        raise ValueError("Unexpected remaining firewall")
    j["phase"] = "restored"
    save(j)
    return dict(status="restored", files=len(j["files"]))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--lab", required=True, action="store_true")
    p.add_argument("action", choices=["apply", "verify", "rollback", "verify-restored"])
    a = p.parse_args()
    if os.geteuid() != 0:
        raise SystemExit("Root in disposable laboratory only")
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
                else verify_restored(j) if a.action == "verify-restored" else verify(j)
            )
        print(json.dumps(d))
