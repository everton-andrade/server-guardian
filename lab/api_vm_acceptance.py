#!/usr/bin/env python3
"""Disposable VMs: JSON regression gate, real API/SQL, all sysctls and two boots.

Requires reference_api/install.sh already run on every selected VM.
Never run alongside other mutating lab scenarios. On failure, preserve fixtures,
transactions and reports for operator recovery instead of masking the failure.
"""
import argparse
import json
import shlex
import subprocess
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.request import Request, urlopen
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "sg-module00-controller-agent-v0.1")]
from control_catalog import Catalog
from control_plans import create_plan, run_plan, reconcile
from controls_cli import remote
from manage import Lab


class Scenario:
    def __init__(self, lab, output):
        self.lab, self.output = lab, output
        self.vms = lab.config["vms"]
        self.private = lab.root / "reference-api-private" / output.name
        self.private.mkdir(mode=0o700, parents=True)
        self.tunnels = {}
        self.states = {}
        self.headers = {}
        self.checks = []
        self.entries = []
        self.journal = lab.root / "frota/journal.sqlite"
        self.state_root = "/var/lib/sg-reference/acceptance/" + output.name

    def tunnel(self, vm):
        name = vm["name"]
        if name in self.tunnels:
            self.tunnels[name].terminate()
            self.tunnels[name].wait(timeout=10)
        port = 19501 + self.vms.index(vm)
        c = self.lab.config
        self.tunnels[name] = subprocess.Popen(
            [
                "ssh",
                "-F",
                "/dev/null",
                "-p",
                str(vm["port"]),
                "-i",
                c["ssh_key"],
                "-o",
                "BatchMode=yes",
                "-o",
                "StrictHostKeyChecking=yes",
                "-o",
                "UserKnownHostsFile=" + c["known_hosts"],
                "-o",
                "ExitOnForwardFailure=yes",
                "-N",
                "-L",
                f"127.0.0.1:{port}:127.0.0.1:18765",
                vm["user"] + "@127.0.0.1",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        deadline = time.monotonic() + 120
        while time.monotonic() < deadline:
            try:
                with urlopen(f"http://127.0.0.1:{port}/health/ready", timeout=3) as r:
                    if r.status == 200:
                        return port
            except OSError:
                time.sleep(1)
        raise RuntimeError(name + " reference API readiness failed")

    def suite(self, vm, phase):
        mode = "baseline" if phase == "baseline" else "verify"
        command = (
            "cd /opt/server-guardian-reference/current; set -a; "
            "source /etc/sg-reference/environment; set +a; "
            "exec runuser -u sg_reference --preserve-environment -- venv/bin/python -m lab.reference_api.acceptance "
            + mode
            + " --credentials /var/lib/sg-reference/credentials.json --state "
            + self.state_root
            + "/state.json --output "
            + self.state_root
            + "/"
            + phase
        )
        self.lab.ssh(
            vm,
            "sudo install -d -o sg_reference -g sg_reference -m 0700 "
            + shlex.quote(self.state_root),
        )
        result = self.lab.ssh(
            vm, "sudo bash -c " + shlex.quote(command), check=False, timeout=300
        )
        report = json.loads(
            self.lab.ssh(
                vm,
                "sudo cat " + self.state_root + "/" + phase + "/report.json",
                timeout=30,
            ).stdout
        )
        folder = self.output / vm["name"] / phase
        folder.mkdir(parents=True)
        (folder / "report.json").write_text(json.dumps(report, indent=2))
        page = self.lab.ssh(
            vm, "sudo cat " + self.state_root + "/" + phase + "/report.html", timeout=30
        ).stdout
        (folder / "report.html").write_text(page)
        assert result.returncode == 0 and report["status"] == "passed", (
            vm["name"] + " " + phase + " failed"
        )
        print(
            vm["name"],
            phase,
            "PASS",
            len(report["checks"]),
            "HTTP/SQL scenarios",
            flush=True,
        )

    def group(self, name, checks):
        targets = []
        hardening = {}
        for group in {v["group"] for v in self.vms}:
            cfg = json.loads((self.lab.root / (group + ".json")).read_text())
            registry = json.loads((self.lab.root / cfg["registry"]).read_text())
            targets.extend(registry["targets"])
            hardening.update(cfg["hardening"])
        targets.sort(key=lambda t: [v["name"] for v in self.vms].index(t["name"]))
        registry = self.output / (name + "-targets.json")
        registry.write_text(json.dumps(dict(schema_version=1, targets=targets)))
        path = self.output / (name + "-group.json")
        path.write_text(
            json.dumps(
                dict(
                    name=name + "-" + self.output.name[-8:],
                    registry=str(registry),
                    checks=checks,
                    hardening=hardening,
                )
            )
        )
        return path

    def run_control(self, entry, action):
        vm, control = entry["vm"], entry["control"]
        target = dict(
            ssh_config=str(
                Path(self.lab.config["audit_controller"]).parent
                / (vm["name"] + ".conf")
            ),
            known_hosts=self.lab.config["known_hosts"],
        )
        receipt = remote(
            target,
            Path(self.lab.config["controller"]),
            json.loads(Path(vm["broker_pin"]).read_text()),
            control,
            entry["tx"],
            action,
            entry.get("plan_hash", "b" * 64),
            entry["baseline"],
        )
        folder = self.output / "receipts" / vm["name"] / control.id
        folder.mkdir(parents=True, exist_ok=True)
        (folder / (action + "-" + str(uuid4()) + ".json")).write_text(
            json.dumps(receipt, indent=2)
        )
        return receipt

    def prepare(self):
        controls = Catalog().controls
        if callable(controls):
            controls = controls()
        for vm in self.vms:
            port = self.tunnel(vm)
            self.suite(vm, "baseline")
            state = json.loads(
                self.lab.ssh(vm, "sudo cat " + self.state_root + "/state.json").stdout
            )
            self.states[vm["name"]] = state
            credentials = json.loads(
                self.lab.ssh(
                    vm, "sudo cat /var/lib/sg-reference/credentials.json"
                ).stdout
            )
            headers = self.private / (vm["name"] + "-headers.json")
            headers.write_text(
                json.dumps({"Authorization": "Bearer " + credentials["alpha"]["token"]})
            )
            headers.chmod(0o600)
            self.headers[vm["name"]] = headers
            self.checks.append(
                dict(
                    name="API " + vm["name"],
                    type="http_json",
                    target=f"http://127.0.0.1:{port}/v1/orders/" + state["order"]["id"],
                    headers_file=str(headers),
                    expect=state["order"],
                )
            )
            for control in controls:
                fixture = "/etc/sysctl.d/zzz-sg-api-lab-" + control.id + ".conf"
                native = int(
                    self.lab.ssh(
                        vm, "sudo cat /proc/sys/" + control.parameter.replace(".", "/")
                    ).stdout
                )
                entry = dict(
                    vm=vm,
                    control=control,
                    tx=str(uuid4()),
                    baseline=(
                        native
                        if native != control.desired
                        else (0 if control.desired else 1)
                    ),
                    native=native,
                    fixture=fixture,
                )
                # Record recovery information before mutating a disposable VM.
                self.entries.append(entry)
                self.save_recovery()
                code = (
                    "import os; f=os.open("
                    + repr(fixture)
                    + ",os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o644); os.write(f,"
                    + repr(
                        (
                            control.parameter + "=" + str(entry["baseline"]) + "\n"
                        ).encode()
                    )
                    + ");os.fsync(f);os.close(f)"
                )
                self.lab.ssh(vm, "sudo python3 -c " + shlex.quote(code))
                self.lab.ssh(
                    vm,
                    "sudo sysctl -qw "
                    + control.parameter
                    + "="
                    + str(entry["baseline"]),
                )

    def save_recovery(self):
        data = [
            dict(
                vm=e["vm"]["name"],
                control=e["control"].id,
                transaction=e["tx"],
                baseline=e["baseline"],
                native=e["native"],
                fixture=e["fixture"],
            )
            for e in self.entries
        ]
        (self.output / "recovery.json").write_text(json.dumps(data, indent=2))

    def failure_gate(self):
        entry = next(e for e in self.entries if e["control"].id == "SG-03-KPTR")
        lab = self.lab
        vm = entry["vm"]
        baseline = entry["baseline"]
        original = self.checks[0]

        class Handler(BaseHTTPRequestHandler):
            def do_GET(handler):
                # Relay real application data; inject only a controller-visible regression
                # while the selected sysctl is at the applied value. Database stays intact.
                req = Request(
                    original["target"],
                    headers=json.loads(self.headers[vm["name"]].read_text()),
                )
                with urlopen(req, timeout=10) as r:
                    data = json.load(r)
                value = int(
                    lab.ssh(vm, "sudo cat /proc/sys/kernel/kptr_restrict").stdout
                )
                if value != baseline:
                    data["total_cents"] = 1
                body = json.dumps(data).encode()
                handler.send_response(200)
                handler.end_headers()
                handler.wfile.write(body)

            def log_message(handler, *args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            group = self.group(
                "api-failure",
                [dict(original, target=f"http://127.0.0.1:{server.server_port}")]
                + self.checks[1:],
            )
            planfile = self.output / "failure-plan.json"
            create_plan(group, self.journal, "SG-03-KPTR", planfile)
            result = run_plan(group, self.journal, planfile, True, "lab-api-regression")
            assert result["status"] == "paused"
            assert result["steps"][0]["status"] == "restored"
            assert all(s["status"] == "queued" for s in result["steps"][1:])
            (self.output / "failure-group.json").write_text(
                json.dumps(result, indent=2)
            )
            assert (
                int(lab.ssh(vm, "sudo cat /proc/sys/kernel/kptr_restrict").stdout)
                == baseline
            )
            self.suite(vm, "after-injected-regression")
            print(
                "Group PASS: HTTP 200 with wrong JSON paused batch, recovered pilot, peers queued",
                flush=True,
            )
        finally:
            server.shutdown()
            thread.join()
            server.server_close()

    def reboot(self, vm):
        self.lab.down(vm)
        self.lab.up(vm)
        self.tunnel(vm)

    def execute(self):
        self.prepare()
        self.failure_gate()
        for entry in self.entries:
            if entry["control"].id != "SG-03-KPTR":
                entry["apply"] = self.run_control(entry, "apply")
        group = self.group("api-success", self.checks)
        planfile = self.output / "success-plan.json"
        plan = create_plan(group, self.journal, "SG-03-KPTR", planfile)
        for target in plan["targets"]:
            entry = next(
                e
                for e in self.entries
                if e["vm"]["name"] == target["name"] and e["control"].id == "SG-03-KPTR"
            )
            entry["tx"] = target["transaction_id"]
            entry["plan_hash"] = plan["plan_hash"]
        self.save_recovery()
        for vm in self.vms:
            result = run_plan(group, self.journal, planfile, True, "lab-api-reboot")
            assert result["status"] == "pending_reboot"
            pending = [
                s["target"] for s in result["steps"] if s["status"] == "pending_reboot"
            ]
            assert pending == [vm["name"]]
            self.suite(vm, "after-apply")
            self.reboot(vm)
            self.suite(vm, "after-apply-reboot")
            result = reconcile(group, self.journal, plan["id"])
            step = next(s for s in result["steps"] if s["target"] == vm["name"])
            assert step["status"] == "verified_after_reboot"
            for entry in [e for e in self.entries if e["vm"] == vm]:
                entry["booted"] = self.run_control(entry, "status")
                assert entry["booted"]["result"]["persistence"]["verified_after_reboot"]
            (self.output / (vm["name"] + "-group-after-reboot.json")).write_text(
                json.dumps(result, indent=2)
            )
        result = run_plan(group, self.journal, planfile, True, "lab-api-complete")
        assert result["status"] == "completed"
        (self.output / "success-group.json").write_text(json.dumps(result, indent=2))
        for vm in self.vms:
            for entry in [e for e in self.entries if e["vm"] == vm]:
                entry["rollback"] = self.run_control(entry, "rollback")
                assert entry["rollback"]["result"]["persistence"]["reboot_required"]
            self.reboot(vm)
            self.suite(vm, "after-rollback-reboot")
            for entry in [e for e in self.entries if e["vm"] == vm]:
                entry["restored"] = self.run_control(entry, "status")
                assert entry["restored"]["result"]["value_after"] == entry["baseline"]
                assert entry["restored"]["result"]["persistence"][
                    "restoration_verified_after_reboot"
                ]
                self.lab.ssh(
                    vm,
                    "sudo rm -- "
                    + shlex.quote(entry["fixture"])
                    + "; sudo sysctl -qw "
                    + entry["control"].parameter
                    + "="
                    + str(entry["native"]),
                )
            # Backup restore occurs on a separate DB and preserves all live records.
            script = (ROOT / "lab/reference_api/backup_restore.sh").read_text()
            backup_script = self.state_root + "/backup_restore.sh"
            command = (
                "set -e; printf %s "
                + shlex.quote(script)
                + " | sudo tee "
                + shlex.quote(backup_script)
                + " >/dev/null; sudo bash "
                + shlex.quote(backup_script)
                + " --lab"
            )
            result = self.lab.ssh(vm, command, timeout=240)
            (self.output / (vm["name"] + "-backup-restore.txt")).write_text(
                result.stdout
            )
            self.tunnel(vm)
            self.suite(vm, "after-backup-restore")
        reconcile(group, self.journal, plan["id"])
        receipts = [
            dict(
                vm=e["vm"]["name"],
                control=e["control"].id,
                **{k: e[k] for k in ["booted", "rollback", "restored"]},
            )
            for e in self.entries
        ]
        (self.output / "control-receipts.json").write_text(
            json.dumps(receipts, indent=2)
        )
        (self.output / "summary.json").write_text(
            json.dumps(
                dict(
                    status="passed",
                    vms=[v["name"] for v in self.vms],
                    controls=sorted({e["control"].id for e in self.entries}),
                    group_json_regression_recovery=True,
                    real_reboots=2 * len(self.vms),
                    external_banking_tested=False,
                ),
                indent=2,
            )
        )

    def close(self):
        for process in self.tunnels.values():
            process.terminate()
            process.wait(timeout=10)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    args = parser.parse_args()
    lab = Lab(args.manifest.resolve())
    output = lab.root / "results" / ("reference-api-" + str(uuid4()))
    output.mkdir(parents=True)
    scenario = Scenario(lab, output)
    print(output, flush=True)
    try:
        scenario.execute()
    finally:
        scenario.close()
    print("PASS", output, flush=True)


if __name__ == "__main__":
    main()
