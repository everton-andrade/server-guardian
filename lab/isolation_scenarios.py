"""Additional fresh adversarial, combination and pilot-group qualification."""

import http.server
import json
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import threading
from uuid import uuid4

from fresh_install_acceptance import command
from sg00.identity import read_public
from control_catalog import Catalog
from controls_cli import remote
from control_broker import request_new, verify_receipt
from operator_flow import Workflow


def json_check(name, target, expected):
    return dict(name=name, type="http_json", target=target, expect=expected)


def signed_target(c):
    return dict(
        ssh_config=str(c["private"] / "admin.conf"),
        known_hosts=c["lab"].config["known_hosts"],
    )


def tunnel(matrix, c, port):
    previous = c.get("tunnel")
    if previous:
        previous[0].terminate()
        previous[0].wait(timeout=10)
    cmd = [
        "ssh",
        "-F",
        str(c["private"] / "admin.conf"),
        "-o",
        "StrictHostKeyChecking=yes",
        "-o",
        "UserKnownHostsFile=" + c["lab"].config["known_hosts"],
        "-o",
        "ExitOnForwardFailure=yes",
        "-N",
        "-L",
        f"127.0.0.1:{port}:127.0.0.1:18765",
        "default",
    ]
    p = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    matrix.tunnels.append(p)
    c["tunnel"] = (p, port)
    import time, urllib.request

    for _ in range(30):
        try:
            with urllib.request.urlopen(
                f"http://127.0.0.1:{port}/health/ready", timeout=3
            ) as r:
                assert json.load(r)["status"] == "ready"
            return json_check(
                "API " + c["vm"]["name"],
                f"http://127.0.0.1:{port}/health/ready",
                dict(status="ready"),
            )
        except OSError:
            if p.poll() is not None:
                raise RuntimeError("SSH tunnel exited")
            time.sleep(1)
    raise RuntimeError("SSH tunnel deadline")


def workflow(matrix, contexts, label, checks):
    folder = matrix.root / "operations" / label
    folder.mkdir(parents=True)
    targets = []
    hardening = {}
    for c in contexts:
        document = json.loads((c["private"] / "targets.json").read_text())
        targets.extend(document["targets"])
        hardening[c["vm"]["name"]] = dict(
            broker_pin=str(c["private"] / "pin.json"),
            controller_state=str(c["controller"]),
            **signed_target(c),
        )
    (folder / "targets.json").write_text(
        json.dumps(dict(schema_version=1, targets=targets))
    )
    group = dict(
        name=label,
        registry=str(folder / "targets.json"),
        checks=checks,
        hardening=hardening,
    )
    (folder / "group.json").write_text(json.dumps(group))
    flow = Workflow(folder / "operation")
    flow.initialize(folder / "group.json")
    flow.audit()
    return flow


def save_flow(matrix, flow, label):
    folder = matrix.root / "reports" / label
    folder.mkdir(parents=True, exist_ok=True)
    flow.report()
    (folder / "batch.json").write_text(json.dumps(flow.batch(), indent=2))
    for name in ["result.json", "result.html", "recovery.json"]:
        p = flow.root / name
        if p.exists():
            shutil.copy2(p, folder / name)


def faults(matrix):
    c = matrix.provision("faults")
    try:
        matrix.install_api(c)
        control = Catalog().lookup("SG-03-KPTR")
        pin = json.loads((c["private"] / "pin.json").read_text())
        request = request_new(
            c["controller"], pin, control, str(uuid4()), "status", "9" * 64, "any"
        )
        ssh = [
            "ssh",
            "-F",
            str(c["private"] / "admin.conf"),
            "-o",
            "StrictHostKeyChecking=yes",
            "-o",
            "UserKnownHostsFile=" + c["lab"].config["known_hosts"],
            "default",
            "sudo -n /opt/server-guardian-hardlinks/sg-controls broker",
        ]

        def wire(document):
            return subprocess.run(
                ssh,
                input=json.dumps(document).encode(),
                capture_output=True,
                timeout=40,
            )

        accepted = wire(request)
        accepted.check_returncode()
        verify_receipt(
            json.loads(accepted.stdout),
            pin,
            read_public(c["controller"] / "identity.json", "controller"),
        )
        replayed = wire(request)
        assert replayed.returncode != 0 and b"replay" in replayed.stderr.lower()
        modified = request_new(
            c["controller"], pin, control, str(uuid4()), "status", "9" * 64, "any"
        )
        other = next(x for x in Catalog().controls if x.id != control.id)
        modified["parameter"] = other.binding("9" * 64, 0)
        tampered = wire(modified)
        assert tampered.returncode != 0 and b"signature" in tampered.stderr.lower()
        (c["public"] / "authorization-negative.json").write_text(
            json.dumps(
                dict(
                    accepted=json.loads(accepted.stdout),
                    replay_refused=True,
                    tamper_refused=True,
                ),
                indent=2,
            )
        )
        config = dict(
            c["lab"].config,
            controller=str(c["controller"]),
            audit_controller=str(c["private"] / "controller"),
        )
        vm = dict(c["vm"], broker_pin=str(c["private"] / "pin.json"))
        config["vms"] = [vm]
        shutil.copy2(c["private"] / "admin.conf", c["private"] / (vm["name"] + ".conf"))
        path = c["private"] / "faults-lab.json"
        path.write_text(json.dumps(config))
        subprocess.run(
            [
                sys.executable,
                str(Path(__file__).parent / "control_faults.py"),
                "--manifest",
                str(path),
                "--control",
                "SG-03-KPTR",
            ],
            check=True,
        )
        matrix.observe(c, "after_crash_and_ownership_cases")
        # Reviewable receipts from the maintained fault harness.
        for p in (c["private"] / "results").rglob("*.json"):
            target = c["public"] / "faults" / p.relative_to(c["private"] / "results")
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, target)
        ctrl = Catalog().lookup("SG-03-KPTR")
        pin = json.loads((c["private"] / "pin.json").read_text())
        native = int(command(c["lab"], vm, "sudo sysctl -n " + ctrl.parameter))
        target = signed_target(c)
        # A valid plan refuses drift occurring after approval.
        flow = workflow(matrix, [c], "external-drift", [])
        plan = flow.plan(ctrl.id)
        command(
            c["lab"], vm, "sudo sysctl -qw " + ctrl.parameter + "=" + str(ctrl.desired)
        )
        batch = flow.apply(plan["plan_hash"])
        assert (
            batch["status"] == "paused"
            and batch["steps"][0]["status"] == "precheck_failed"
        )
        command(c["lab"], vm, "sudo sysctl -qw " + ctrl.parameter + "=" + str(native))
        save_flow(matrix, flow, "external-drift")
        # Missing declaration must not execute a previously approved control.
        flow = workflow(matrix, [c], "missing-declaration", [])
        plan = flow.plan(ctrl.id)
        declaration = (
            "/opt/server-guardian-hardlinks/current/controls/" + ctrl.id + ".json"
        )
        command(
            c["lab"], vm, "sudo mv " + declaration + " /root/sg-declaration-held.json"
        )
        try:
            batch = flow.apply(plan["plan_hash"])
            assert batch["status"] == "paused"
            assert (
                int(command(c["lab"], vm, "sudo sysctl -n " + ctrl.parameter)) == native
            )
        finally:
            command(
                c["lab"], vm, "sudo mv /root/sg-declaration-held.json " + declaration
            )
        save_flow(matrix, flow, "missing-declaration")
        # An external edit of the managed file must survive a refused recovery.
        tx = str(uuid4())
        intent = "7" * 64
        receipt = remote(
            target, c["controller"], pin, ctrl, tx, "apply", intent, native
        )
        managed = receipt["result"]["persistence"]["file"]
        command(c["lab"], vm, "sudo cp -p " + managed + " /root/sg-managed-file.saved")
        command(
            c["lab"],
            vm,
            "sudo sh -c "
            + shlex.quote("printf '# external operator edit\\n' >> " + managed),
        )
        try:
            try:
                remote(
                    target, c["controller"], pin, ctrl, tx, "rollback", intent, native
                )
            except subprocess.CalledProcessError:
                pass
            else:
                raise AssertionError("External file edit was overwritten")
            assert "external operator edit" in command(
                c["lab"], vm, "sudo cat " + managed
            )
        finally:
            command(c["lab"], vm, "sudo cp -p /root/sg-managed-file.saved " + managed)
        # Recovery remains possible when the Controller private key is unavailable.
        key = c["controller"] / "private.key"
        offline = key.with_suffix(".offline")
        key.rename(offline)
        try:
            recovered = json.loads(
                command(
                    c["lab"],
                    vm,
                    "sudo /opt/server-guardian-hardlinks/sg-controls recover "
                    + tx
                    + " --confirm",
                )
            )
            verify_receipt(recovered, pin)
            assert recovered["result"]["phase"] == "restored"
        finally:
            offline.rename(key)
        (c["public"] / "local-recovery.json").write_text(
            json.dumps(recovered, indent=2)
        )
        matrix.observe(c, "after_drift_dependency_and_key_loss")
        matrix.rows.append(
            dict(
                scenario="fresh_adversarial",
                status="passed",
                checks=[
                    "replay refused",
                    "tampered signed request refused",
                    "crash after write",
                    "saved-declaration recovery",
                    "legacy ownership conflict",
                    "cross-boot recovery",
                    "post-approval drift refused",
                    "missing declaration refused",
                    "external managed file edit preserved",
                    "local recovery without Controller key",
                ],
                reports=str(c["public"].relative_to(matrix.root)),
            )
        )
        matrix.save()
    finally:
        matrix.dispose(c)


def combined(matrix):
    c = matrix.provision("combined")
    flows = []
    try:
        matrix.install_api(c)
        check = tunnel(matrix, c, 19331)
        original = {
            x.parameter: int(
                command(c["lab"], c["vm"], "sudo sysctl -n " + x.parameter)
            )
            for x in Catalog().controls
        }
        for ctrl in Catalog().controls:
            flow = workflow(matrix, [c], "combined-" + ctrl.id, [check])
            plan = flow.plan(ctrl.id)
            batch = flow.apply(plan["plan_hash"])
            assert batch["status"] == "pending_reboot"
            flows.append(flow)
        matrix.observe(c, "supported_set_applied")
        c["lab"].down(c["vm"])
        c["lab"].up(c["vm"])
        tunnel(matrix, c, 19331)
        matrix.observe(c, "supported_set_after_reboot")
        for flow in flows:
            assert flow.verify()["status"] == "completed"
        for flow in reversed(flows):
            flow.recover(True)
        c["lab"].down(c["vm"])
        c["lab"].up(c["vm"])
        tunnel(matrix, c, 19331)
        matrix.observe(c, "supported_set_after_recovery_reboot")
        for flow in flows:
            assert all(s["status"] == "restored" for s in flow.verify()["steps"])
            save_flow(
                matrix,
                flow,
                "combined-" + flow.batch()["plan"]["control"]["control_id"],
            )
        for key, value in original.items():
            assert int(command(c["lab"], c["vm"], "sudo sysctl -n " + key)) == value
        matrix.rows.append(
            dict(
                scenario="fresh_supported_set_combination",
                status="passed",
                controls=[c.id for c in Catalog().controls],
                reboots=2,
                limits="One supported full-set combination; not every subset/permutation.",
            )
        )
        matrix.save()
    finally:
        matrix.dispose(c)


def groups(matrix):
    contexts = []
    server = None
    try:
        first = matrix.provision("groups-pilot", name="ubuntu", port=32331)
        contexts.append(first)
        matrix.install_api(first)
        second = matrix.provision(
            "groups-peer",
            name="noble",
            port=32332,
            controller_state=first["controller"],
        )
        contexts.append(second)
        matrix.install_api(second)
        assert (
            json.loads((first["private"] / "agent.json").read_text())["id"]
            != json.loads((second["private"] / "agent.json").read_text())["id"]
        )
        assert first["controller"].resolve() == second["controller"].resolve()
        checks = [tunnel(matrix, c, 19331 + i) for i, c in enumerate(contexts)]
        ctrl = Catalog().lookup("SG-03-KPTR")
        switch = {"fail_on_apply": True}
        observations = []

        class Gate(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                value = int(
                    command(
                        first["lab"], first["vm"], "sudo sysctl -n " + ctrl.parameter
                    )
                )
                healthy = not (switch["fail_on_apply"] and value == ctrl.desired)
                observations.append(dict(value=value, healthy=healthy))
                data = json.dumps(dict(healthy=healthy)).encode()
                self.send_response(200)
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *args):
                pass

        server = http.server.ThreadingHTTPServer(("127.0.0.1", 19333), Gate)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        checks.append(
            json_check(
                "Synthetic semantic gate",
                "http://127.0.0.1:19333",
                dict(healthy=True),
            )
        )
        original = {
            c["vm"]["name"]: int(
                command(c["lab"], c["vm"], "sudo sysctl -n " + ctrl.parameter)
            )
            for c in contexts
        }
        assert all(
            v != ctrl.desired for v in original.values()
        ), "Explicit fixture needed for naturally compliant group"
        flow = workflow(matrix, contexts, "group-pilot-failure", checks)
        plan = flow.plan(ctrl.id)
        batch = flow.apply(plan["plan_hash"])
        assert batch["status"] == "paused"
        assert [(s["target"], s["status"]) for s in batch["steps"]] == [
            (first["vm"]["name"], "restored"),
            (second["vm"]["name"], "queued"),
        ]
        for c in contexts:
            assert (
                int(command(c["lab"], c["vm"], "sudo sysctl -n " + ctrl.parameter))
                == original[c["vm"]["name"]]
            )
            matrix.observe(c, "pilot_failure_guard")
        save_flow(matrix, flow, "group-pilot-failure")
        switch["fail_on_apply"] = False
        flow = workflow(matrix, contexts, "group-success", checks)
        plan = flow.plan(ctrl.id)
        batch = flow.apply(plan["plan_hash"])
        boots = []
        while batch["status"] == "pending_reboot":
            waiting = [s for s in batch["steps"] if s["status"] == "pending_reboot"]
            assert len(waiting) == 1
            c = next(c for c in contexts if c["vm"]["name"] == waiting[0]["target"])
            c["lab"].down(c["vm"])
            c["lab"].up(c["vm"])
            tunnel(matrix, c, 19331 + contexts.index(c))
            matrix.observe(c, "group_apply_reboot")
            boots.append(c["vm"]["name"])
            batch = flow.verify()
            if len(boots) == 1:
                assert batch["steps"][1]["status"] == "queued"
            if batch["status"] != "completed":
                batch = flow.apply(plan["plan_hash"])
        assert batch["status"] == "completed" and boots == [c["vm"]["name"] for c in contexts]
        assert flow.apply(plan["plan_hash"])["status"] == "completed"
        flow.recover(True)
        for c in contexts:
            c["lab"].down(c["vm"])
            c["lab"].up(c["vm"])
            tunnel(matrix, c, 19331 + contexts.index(c))
            matrix.observe(c, "group_recovery_reboot")
            flow.verify()
        assert all(s["status"] == "restored" for s in flow.batch()["steps"])
        for c in contexts:
            assert (
                int(command(c["lab"], c["vm"], "sudo sysctl -n " + ctrl.parameter))
                == original[c["vm"]["name"]]
            )
        save_flow(matrix, flow, "group-success")
        (matrix.root / "reports/group-gate.json").write_text(
            json.dumps(observations, indent=2)
        )
        matrix.rows.append(
            dict(
                scenario="fresh_group",
                status="passed",
                control=ctrl.id,
                shared_controller=True,
                distinct_agents=True,
                pilot_failure="pilot restored; peer queued and native value preserved",
                apply_order=boots,
                reboots=4,
                synthetic_gate="HTTP200 with wrong JSON after apply; actual API stayed healthy",
            )
        )
        matrix.save()
    finally:
        if server:
            server.shutdown()
            server.server_close()
        for c in reversed(contexts):
            matrix.dispose(c)


def run_scenario(matrix, name):
    {"faults": faults, "combined": combined, "groups": groups}[name](matrix)
