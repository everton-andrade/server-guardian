"""Exercise the active desktop user session and record client-visible checks."""
import argparse
import json
from pathlib import Path

from fresh_install_acceptance import Lab, send


def probe(config, output):
    lab = Lab(config)
    vm, = lab.config["vms"]
    results = {}
    for name, command in (
        ("role_desktop_probe.sh", "sh ~/sg-role/role_desktop_probe.sh"),
        ("role_keyring.py", 'export DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/$(id -u)/bus; python3 ~/sg-role/role_keyring.py'),
    ):
        if name.endswith(".py") and vm["name"] != "ubuntu-desktop":
            continue
        send(lab, vm, Path(__file__).with_name(name).read_bytes(), f"cat > ~/sg-role/{name}")
        proc = lab.ssh(vm, command, check=False, timeout=300)
        results[name] = dict(passed=proc.returncode == 0, output=proc.stdout[-1500:], error=proc.stderr[-1000:])
        output.write_text(json.dumps(results, indent=2))
    return all(v["passed"] for v in results.values())


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("config", type=Path)
    p.add_argument("report", type=Path)
    args = p.parse_args()
    raise SystemExit(0 if probe(args.config, args.report) else 1)
