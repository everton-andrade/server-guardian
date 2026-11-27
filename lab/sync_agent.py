#!/usr/bin/env python3
"""Update audit Agents in the reusable laboratory, preserving their identity."""
import argparse
import io
import json
import subprocess
import sys
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "sg-module00-controller-agent-v0.1")]
from manage import Lab


def sync(lab, vm):
    payload = io.BytesIO()
    with tarfile.open(fileobj=payload, mode="w:gz") as tar:
        libs = Path(vm["python_dependencies"])
        for name in ("pydantic", "pydantic_core", "typing_extensions.py", "annotated_types", "typing_inspection"):
            tar.add(libs / name, arcname=name, filter=lambda info: None if "__pycache__" in info.name else info)
        for name in ("sg00", "server_guardian_core"):
            tar.add(ROOT / "sg-module00-controller-agent-v0.1" / name, arcname=name,
                    filter=lambda info: None if "__pycache__" in info.name else info)
        entry = b"import sys\nsys.path.insert(0, '/home/tester/fleet-lib')\nfrom sg00.agent import main\nraise SystemExit(main())\n"
        info = tarfile.TarInfo("entry.py")
        info.size, info.mode = len(entry), 0o644
        tar.addfile(info, io.BytesIO(entry))
    command = ["ssh", "-F", "/dev/null", "-p", str(vm["port"]), "-i", lab.config["ssh_key"],
               "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=yes",
               "-o", "UserKnownHostsFile=" + lab.config["known_hosts"],
               vm["user"] + "@127.0.0.1"]
    subprocess.run(command + ["mkdir -p /home/tester/fleet-lib; tar xzf - -C /home/tester/fleet-lib"],
                   input=payload.getvalue(), check=True, timeout=60, capture_output=True)
    # New installs reuse the enrolled identity stored in private laboratory state.
    state = Path(vm["agent_state"])
    identity_payload = io.BytesIO()
    with tarfile.open(fileobj=identity_payload, mode="w:gz") as tar:
        for name in ("identity.json", "private.key"):
            if (state / name).exists():
                tar.add(state / name, arcname=name)
        tar.add(Path(lab.config["audit_controller"]) / "identity.json", arcname="controller.json")
    setup = """set -e
sudo mkdir -p /home/vagrant/.local/state
sudo chown tester /home/vagrant/.local/state
s=/home/vagrant/.local/state/server-guardian-agent
if [ ! -e "$s" ]; then
    mkdir -m 700 "$s"
    tar xzf - -C "$s"
else
    cat >/dev/null
fi
printf '%s\n' '#!/bin/sh' 'exec /usr/bin/python3 -I /home/tester/fleet-lib/entry.py --state /home/vagrant/.local/state/server-guardian-agent "$@"' | sudo tee /usr/local/bin/sg-audit-agent >/dev/null
sudo chmod 755 /usr/local/bin/sg-audit-agent
cat "$s/identity.json"
"""
    result = subprocess.run(command + [setup], input=identity_payload.getvalue(),
                            check=True, timeout=30, capture_output=True)
    expected = json.loads((state / "identity.json").read_text())
    if json.loads(result.stdout) != expected:
        raise RuntimeError(vm["name"] + " has a different enrolled Agent identity")
    print(vm["name"], "PASS Agent updated; identity preserved", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, type=Path)
    args = parser.parse_args()
    lab = Lab(args.manifest.resolve())
    for vm in lab.config["vms"]:
        sync(lab, vm)
