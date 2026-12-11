"""Acceptance on a fresh disposable tester VM described by lab/manage.py."""
import argparse
import json
from pathlib import Path
import subprocess

from fresh_install_acceptance import Lab, send
from guest_reboot import reboot_guest

ROOT = Path(__file__).resolve().parents[1]
BENCH = "/home/tester/sg-role/src/docs/lab/ensaio-debian13"
CASES = {"debian-desktop": ("debian", "13"), "ubuntu-server": ("ubuntu", "24.04"),
         "ubuntu-desktop": ("ubuntu", "24.04")}


def cycle(config, role, report):
    lab = Lab(config)
    vm, = lab.config["vms"]
    if vm["name"] != role or vm["user"] != "tester":
        raise ValueError("Role and disposable guest identity must match")
    data = {"role": role, "commit": subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(), "checks": {}}

    def checkpoint():
        pending = report.with_suffix(".tmp")
        pending.write_text(json.dumps(data, indent=2) + "\n")
        pending.replace(report)

    def check(name, command, timeout=240):
        proc = lab.ssh(vm, "set -eu\n" + command, timeout=timeout, check=False)
        data["checks"][name] = {"passed": proc.returncode == 0, "output": proc.stdout[-2500:],
                                "error": proc.stderr[-1500:]}
        checkpoint()
        if proc.returncode:
            raise RuntimeError(name)

    try:
        distribution, version = CASES[role]
        check("identity", f'systemd-detect-virt --vm >/dev/null; . /etc/os-release; echo "$PRETTY_NAME"; test "$ID" = {distribution}; '
              f'test "$VERSION_ID" = {version}; test "$(id -un)" = tester; test ! -e ~/bench-transactions; mkdir -pm 700 ~/sg-role')
        archive = subprocess.check_output(["git", "archive", "--format=tar.gz", "--prefix=src/", "HEAD"], cwd=ROOT)
        send(lab, vm, archive, "tar xzf - -C ~/sg-role")
        check("install", "sudo bash ~/sg-role/src/hardening/install.sh")
        check("fixture", f'python3 {BENCH}/fixture.py init; '
              f"sed 's@/opt/guardian-bench@{BENCH}@' {BENCH}/fixture.service | "
              'sudo tee /etc/systemd/system/sg-role-fixture.service >/dev/null; '
              'sudo systemctl daemon-reload; sudo systemctl enable --now sg-role-fixture')
        check("api-before", f"python3 {BENCH}/fixture.py probe")
        if role.endswith("desktop"):
            from role_desktop import probe
        for phase in ("apply", "rebooted", "rollback", "restored"):
            if phase in ("rebooted", "restored"):
                data["checks"]["boot-" + phase] = reboot_guest(lab, vm)
                checkpoint()
            check(phase, f"python3 {BENCH}/catalogo.py {phase}")
            check("api-" + phase, f"python3 {BENCH}/fixture.py probe")
            check("network-" + phase, "ip route show default | grep default; getent hosts localhost; "
                  "sudo -n /usr/bin/true; systemctl is-active ssh")
            if role.endswith("desktop") and phase in ("rebooted", "restored"):
                path = report.with_name(f"{role}-session-{phase}.json")
                try:
                    observation = {"passed": probe(config, path)}
                except (OSError, RuntimeError, subprocess.TimeoutExpired) as error:
                    observation = {"passed": False, "error": type(error).__name__}
                data["checks"]["desktop-" + phase] = observation
                checkpoint()
        data["cycle_complete"] = True
        data["checks_passed"] = all(entry.get("passed", True) for entry in data["checks"].values())
    except Exception as exc:
        data["cycle_complete"] = False
        data["failure"] = type(exc).__name__ + ": " + str(exc)[:400]
        raise
    finally:
        checkpoint()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path)
    parser.add_argument("role", choices=CASES)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    cycle(args.config, args.role, args.report)
