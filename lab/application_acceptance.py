#!/usr/bin/env python3
"""Disposable VM fixture: HTTP/SQLite during apply and same-boot recovery.

Reboot persistence is tested separately by persistence_acceptance and groups.
"""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path
from urllib.request import urlopen
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "sg-module00-controller-agent-v0.1")]
from control_plans import create_plan, run_plan, reconcile
from control_catalog import Catalog
from manage import Lab


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--control", default="SG-03-DMESG")
    args = parser.parse_args()
    lab = Lab(args.manifest.resolve())
    control = Catalog().lookup(args.control)
    config = json.loads((lab.root / "aplicacoes.json").read_text())
    registry = json.loads((lab.root / config["registry"]).read_text())
    journal = lab.root / "frota/journal.sqlite"
    output = lab.root / "results" / ("applications-" + str(uuid4()))
    output.mkdir(parents=True)
    baseline = 0 if control.desired else 1
    proc = "/proc/sys/" + control.parameter.replace(".", "/")
    for index, vm in enumerate(
        v for v in lab.config["vms"] if v["group"] == "aplicacoes"
    ):
        original = int(lab.ssh(vm, "sudo cat " + proc).stdout)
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
            "StrictHostKeyChecking=yes",
            "-o",
            "UserKnownHostsFile=" + lab.config["known_hosts"],
            vm["user"] + "@127.0.0.1",
        ]
        tunnel = None
        recovered = False

        def observe():
            script = (
                """python3 -c 'import sqlite3; from pathlib import Path; c=sqlite3.connect(Path.home()/"sg-api/service.sqlite"); assert c.execute("PRAGMA integrity_check").fetchone()==("ok",); assert c.execute("SELECT message FROM records WHERE id=1").fetchone()==("guardian-test",); print("SQLite verified")'
systemctl show --property=MainPID --value sg-generic-api
sudo cat """
                + proc
            )
            return lab.ssh(vm, script).stdout.splitlines()

        try:
            subprocess.run(
                command + ["mkdir -p sg-api; cat >sg-api/service.py"],
                input=(ROOT / "lab/fixtures/api.py").read_bytes(),
                check=True,
                capture_output=True,
            )
            lab.ssh(
                vm,
                "sudo systemd-run --collect --unit=sg-generic-api --property=User=tester /usr/bin/python3 /home/tester/sg-api/service.py",
            )
            port = 19301 + index
            tunnel = subprocess.Popen(
                command[:-1]
                + [
                    "-N",
                    "-o",
                    "ExitOnForwardFailure=yes",
                    "-L",
                    f"127.0.0.1:{port}:127.0.0.1:18764",
                    command[-1],
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            url = f"http://127.0.0.1:{port}/records/1"
            for _ in range(30):
                try:
                    with urlopen(url, timeout=2) as response:
                        assert response.read() == b"guardian-test"
                    break
                except OSError:
                    time.sleep(1)
            else:
                raise RuntimeError("Application did not start")
            single = dict(config, name="lab-api-" + vm["name"] + "-" + output.name[-8:])
            targets = [t for t in registry["targets"] if t["name"] == vm["name"]]
            assert len(targets) == 1
            subset = output / (vm["name"] + "-targets.json")
            subset.write_text(json.dumps(dict(registry, targets=targets)))
            single["registry"] = str(subset)
            single["checks"] = [dict(name="API/SQLite", type="http", target=url)]
            group = output / (vm["name"] + "-group.json")
            group.write_text(json.dumps(single))
            lab.ssh(vm, "sudo sysctl -qw " + control.parameter + "=" + str(baseline))
            before = observe()
            planfile = output / (vm["name"] + "-plan.json")
            plan = create_plan(group, journal, control.id, planfile)
            batch = run_plan(group, journal, planfile, True, "lab-api")
            assert batch["status"] in ("completed", "pending_reboot")
            after = observe()
            assert (
                before[1] == after[1]
                and int(after[1]) > 0
                and int(after[-1]) == control.desired
            )
            tx = plan["targets"][0]["transaction_id"]
            lab.ssh(
                vm,
                "sudo /opt/server-guardian-hardlinks/sg-controls recover "
                + tx
                + " --confirm",
            )
            restored = observe()
            assert restored == before
            batch = reconcile(group, journal, plan["id"])
            assert batch["steps"][0]["status"] == "restored"
            recovered = True
            (output / (vm["name"] + ".json")).write_text(
                json.dumps(
                    dict(
                        before=before,
                        after=after,
                        restored=restored,
                        batch=batch,
                        reboot_tested=False,
                    ),
                    indent=2,
                )
            )
            print(
                vm["name"],
                control.id,
                "PASS HTTP, SQLite, unchanged PID, same-boot file/runtime recovery",
                flush=True,
            )
        finally:
            if tunnel:
                tunnel.terminate()
                tunnel.wait(timeout=10)
            lab.ssh(vm, "sudo systemctl stop sg-generic-api", check=False)
            # Do not hide a failed owned transaction by overwriting its value.
            if recovered:
                lab.ssh(
                    vm, "sudo sysctl -qw " + control.parameter + "=" + str(original)
                )
    print(output, flush=True)


if __name__ == "__main__":
    main()
