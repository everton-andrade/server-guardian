#!/usr/bin/env python3
"""Verify signed hardlinks operations against enrolled, running laboratory VMs."""
import argparse
import io
import json
import subprocess
import sys
import tarfile
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "sg-module00-controller-agent-v0.1")]
from sg_hardlinks import make_request, verify_receipt
from sg00.identity import read_public
from manage import Lab


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, type=Path)
    args = parser.parse_args()
    lab = Lab(args.manifest.resolve())
    controller = Path(lab.config["controller"])
    public = read_public(controller / "identity.json", "controller")
    payload = io.BytesIO()
    with tarfile.open(fileobj=payload, mode="w:gz") as tar:
        for directory in ("tools", "hardening", "sg-module00-controller-agent-v0.1/sg00", "sg-module00-controller-agent-v0.1/server_guardian_core"):
            for path in (ROOT / directory).glob("*.py"):
                tar.add(path, arcname=str(path.relative_to(ROOT)))
        tar.add(ROOT / "hardening/install.sh", arcname="hardening/install.sh")
        tar.add(ROOT/"hardening/server-guardian-persistence.service",arcname="hardening/server-guardian-persistence.service")
        for path in (ROOT / "controls").glob("SG-*.json"):
            tar.add(path, arcname=str(path.relative_to(ROOT)))
        tar.add(ROOT / "modules/__init__.py", arcname="modules/__init__.py")
        for path in (ROOT / "modules/module_08").rglob("*.py"):
            tar.add(path, arcname=str(path.relative_to(ROOT)))
    results = []
    for vm in lab.config["vms"]:
        # Deployment uses fixed paths inside the enrolled disposable guest.
        command = [
            "ssh", "-F", "/dev/null", "-p", str(vm["port"]), "-i", lab.config["ssh_key"],
            "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=yes",
            "-o", "GlobalKnownHostsFile=/dev/null",
            "-o", "UserKnownHostsFile=" + lab.config["known_hosts"],
            vm["user"] + "@127.0.0.1",
        ]
        subprocess.run(command + ["set -e; mkdir -p /home/tester/sg-lab-current; tar xzf - -C /home/tester/sg-lab-current; sudo bash /home/tester/sg-lab-current/hardening/install.sh"],
                       input=payload.getvalue(), check=True, capture_output=True, timeout=60)
        pin = json.loads(Path(vm["broker_pin"]).read_text())
        tx = str(uuid4())
        receipts = []
        for action in ("status", "apply", "rollback"):
            request = make_request(controller, pin, action, tx)
            response = subprocess.run(command + ["sudo -n /opt/server-guardian-hardlinks/sg-hardlinks broker"],
                                      input=json.dumps(request).encode(), check=True,
                                      capture_output=True, timeout=30)
            signed = json.loads(response.stdout)
            result = verify_receipt(signed, pin, public, expected=request)
            receipts.append(signed)
            if action == "apply":
                assert result["value_after"] == 1
        assert receipts[-1]["result"]["value_after"] == receipts[0]["result"]["value_after"]
        results.append(dict(machine=vm["name"], passed=True, receipts=receipts))
        print(vm["name"], "PASS signed status/apply/rollback", flush=True)
    output = lab.root / "results" / str(uuid4())
    output.mkdir(mode=0o700, parents=True)
    (output / "signed-smoke.json").write_text(json.dumps(results, indent=2))
    print(output)


if __name__ == "__main__":
    main()
