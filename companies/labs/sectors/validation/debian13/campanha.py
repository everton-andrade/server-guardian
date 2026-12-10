"""Composição experimental para a VM Debian CLI privada do Labs."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path("/opt/guardian-bench/server-guardian")
sys.path.insert(0, str(ROOT))
from lab import ubuntu_report_trial as report
from lab.scap_block_trial import SYSCTL as system_network

STATE = Path("/var/lib/guardian-labs-campanha")
PROFILE = "ubuntu_profile_trial"
REPORT = "ubuntu_report_trial"
# Dependências verificadas antes de iniciar um bloco.
STEPS = [
    (PROFILE, "KRNL-5820", ()), (PROFILE, "AUTH-9262", ("/etc/security/pwquality.conf",)),
    (PROFILE, "AUTH-9286", ()), (PROFILE, "AUTH-9328", ()),
    (PROFILE, "USB-1000", ()), (PROFILE, "NETW-3200", ()), (PROFILE, "SSH-7408", ()),
    (REPORT, "BANN-7126", ()), (REPORT, "BANN-7130", ()),
    (REPORT, "FILE-7524", tuple(report.MODE_STEPS["FILE-7524"])),
    (REPORT, "FILE-7524-CRONTAB", ("/etc/crontab",)), (REPORT, "HRDN-7222", ("/usr/bin/x86_64-linux-gnu-as",)),
    (REPORT, "PKGS-7370", ("/etc/default/debsums",)), (REPORT, "ACCT-9626", ("/etc/default/sysstat",)),
    (REPORT, "ACCT-9628", ("/sbin/auditctl",)), (REPORT, "ACCT-BOOT", ("/sbin/auditctl",)),
    (REPORT, "ACCT-BACKLOG", ("/sbin/auditctl",)), (REPORT, "FINT-4350", ("/usr/bin/aide",)),
    (REPORT, "HRDN-7230", ("/usr/bin/rkhunter",)), (REPORT, "KRNL-6000", ()),
    ("fixture","BOOT-5264", ("/etc/systemd/system/guardian-fixture.service",)),
    ("scap_block_trial","sistema-rede", ()),
    ("scap_log_modes_trial","logs", ()),
    ("scap_access_block_trial","acesso-firewall", ("/usr/sbin/nft","/etc/security/pwquality.conf","/etc/crontab")),
]
JOURNAL = STATE / "etapas.json"

def save(entries):
    temporary = JOURNAL.with_suffix(".tmp")
    temporary.write_text(json.dumps(entries,indent=2))
    with temporary.open() as stream:
        os.fsync(stream.fileno())
    temporary.replace(JOURNAL)

def invoke(module, name, rollback):
    if name == "KRNL-6000":
        path = "/etc/sysctl.d/99-sg-report.conf"
        extra = []
        for line in report.FILE_STEPS[name][path].splitlines():
            if "=" not in line:
                extra.append(line)
                continue
            key, value = (part.strip() for part in line.split("=", 1))
            if key in system_network:
                if int(value) != system_network[key]:
                    raise ValueError("Conflito de perfil: " + key)
            else:
                extra.append(line)
        report.FILE_STEPS[name] = {path: "\n".join(extra) + "\n"}
        report.STATE.mkdir(mode=0o700, exist_ok=True)
        report.run(name, rollback)
        return
    if module == "fixture":
        # Reutiliza o journal de arquivos do Labs. Apenas o serviço sintético existe aqui.
        report.FILE_STEPS[name] = {"/etc/systemd/system/guardian-fixture.service.d/sg-sandbox.conf":
            report.SANDBOX + "ProtectSystem=strict\nProtectHome=tmpfs\nBindReadOnlyPaths=/home/tester/.guardian-comparativo\n"}
        report.STATE.mkdir(mode=0o700, exist_ok=True)
        report.run(name, rollback)
        return
    args = [sys.executable,"-m","lab."+module]
    if module in (PROFILE, REPORT):
        if module == REPORT:
            args.append("--lab")
        args.append(name)
        if rollback:
            args.append("--rollback")
    else:
        args += ["--lab", "rollback" if rollback else "apply"]
    subprocess.run(args,cwd=ROOT,check=True,timeout=180)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lab",action="store_true",required=True)
    parser.add_argument("action",choices=("apply","rollback"))
    action=parser.parse_args().action
    release = __import__("platform").freedesktop_os_release()
    if (os.geteuid(),release["ID"],release["VERSION_ID"]) != (0,"debian","13") or subprocess.run(["systemd-detect-virt","--vm","--quiet"]).returncode or not Path("/etc/systemd/system/guardian-fixture.service").is_file():
        raise SystemExit("Requer VM Debian 13 de referência com fixture instalada.")
    os.umask(0o077)
    STATE.mkdir(mode=0o700,exist_ok=True)
    with (STATE/"lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX | fcntl.LOCK_NB)
        entries=json.loads(JOURNAL.read_text()) if JOURNAL.exists() else []
        if action=="apply":
            if JOURNAL.exists():
                raise SystemExit("Já existe campanha. Consulte o journal ou recupere o snapshot.")
            for module,name,required in STEPS:
                missing=[p for p in required if not Path(p).exists()]
                if name=="KRNL-6000":
                    for line in report.FILE_STEPS[name]["/etc/sysctl.d/99-sg-report.conf"].splitlines():
                        if "=" in line:
                            path=Path("/proc/sys")/line.split("=")[0].strip().replace(".","/")
                            if not path.exists():
                                missing.append(str(path))
                reason = None
                if name == "acesso-firewall" and not missing:
                    from lab.scap_access_block_trial import nft_state
                    if nft_state().get("nftables"):
                        reason = "Firewall ativo preexistente. Preservado."
                    elif any(Path(path).exists() for path in ("/etc/cron.allow","/etc/at.allow")):
                        reason = "Política de agendamento preexistente."
                entry=dict(step=name, status="blocked" if reason else "missing" if missing else "pending", missing=missing, reason=reason)
                entries.append(entry)
                save(entries)
                if missing or reason:
                    continue
                invoke(module,name,False)
                entry["status"]="applied"
                save(entries)
        else:
            if not entries:
                raise SystemExit("Sem journal")
            allowed={name:module for module,name,_ in STEPS}
            for entry in reversed(entries):
                if entry["status"] in {"applied","pending"}:
                    invoke(allowed[entry["step"]],entry["step"],True)
                    entry["status"]="restored"
                    save(entries)
        subprocess.run(["sshd","-t"],check=True)
        subprocess.run(["visudo","-cf","/etc/sudoers"],check=True)
        subprocess.run(["update-grub"],check=True)
        subprocess.run(["systemctl","daemon-reload"],check=True)
        subprocess.run(["systemctl","restart","guardian-fixture"],check=True)
        subprocess.run(["systemctl","reload","ssh"],check=True)
if __name__ == "__main__":
    main()
