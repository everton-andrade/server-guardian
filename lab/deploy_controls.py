"""Install current controls on enrolled disposable VMs without running hardening."""

import argparse
import io
import json
import subprocess
import sys
import tarfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "sg-module00-controller-agent-v0.1")]
from manage import Lab
from control_catalog import Catalog, digest


def payload():
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as tar:
        for folder in (
            "tools",
            "hardening",
            "sg-module00-controller-agent-v0.1/sg00",
            "sg-module00-controller-agent-v0.1/server_guardian_core",
        ):
            for path in (ROOT / folder).glob("*.py"):
                tar.add(path, arcname=str(path.relative_to(ROOT)))
        tar.add(ROOT / "hardening/install.sh", arcname="hardening/install.sh")
        tar.add(
            ROOT / "hardening/server-guardian-persistence.service",
            arcname="hardening/server-guardian-persistence.service",
        )
        for path in (ROOT / "controls").glob("SG-*.json"):
            tar.add(path, arcname=str(path.relative_to(ROOT)))
        tar.add(ROOT / "modules/__init__.py", arcname="modules/__init__.py")
        for path in (ROOT / "modules/module_08").rglob("*.py"):
            tar.add(path, arcname=str(path.relative_to(ROOT)))
    return buffer.getvalue()


def install(lab, vm, data, expected):
    command = [
        "ssh",
        "-F",
        "/dev/null",
        "-p",
        str(vm["port"]),
        "-i",
        lab.config["ssh_key"],
        "-o",
        "BatchMode=yes",
        "-o",
        "ConnectTimeout=4",
        "-o",
        "StrictHostKeyChecking=yes",
        "-o",
        "GlobalKnownHostsFile=/dev/null",
        "-o",
        "UserKnownHostsFile=" + lab.config["known_hosts"],
        vm["user"] + "@127.0.0.1",
    ]
    script = """set -e
stage=$(mktemp -d /home/tester/sg-deploy.XXXXXXXX)
trap 'rm -rf -- "$stage"' EXIT
tar xzf - -C "$stage"
sudo bash "$stage/hardening/install.sh" >/dev/null
/opt/server-guardian-hardlinks/sg-controls catalog
"""
    deadline = time.monotonic() + 240
    while True:
        result = subprocess.run(
            command + [script], input=data, capture_output=True, timeout=90
        )
        if result.returncode == 0:
            installed = {c["control_id"]: digest(c) for c in json.loads(result.stdout)}
            if installed != expected:
                raise RuntimeError("Installed catalog differs from source")
            print(
                vm["name"],
                "PASS fresh deployment, catalog hashes and preserved identity state",
                flush=True,
            )
            return
        if result.returncode != 255 or time.monotonic() > deadline:
            raise RuntimeError(vm["name"] + ": " + result.stderr.decode()[:1000])
        time.sleep(3)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--manifest", required=True, type=Path)
    args = p.parse_args()
    lab = Lab(args.manifest)
    data = payload()
    expected = {c.id: c.hash for c in Catalog().controls}
    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = [
            pool.submit(install, lab, vm, data, expected) for vm in lab.config["vms"]
        ]
        for future in futures:
            future.result()


if __name__ == "__main__":
    main()
