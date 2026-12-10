"""Disposable VMs only: prove each persistent file wins, and rollback survives boot."""

import argparse
import json
import shlex
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [
    str(ROOT),
    str(ROOT / "tools"),
    str(ROOT / "sg-module00-controller-agent-v0.1"),
]
from manage import Lab
from control_catalog import Catalog, digest
from controls_cli import remote


def verify_machine(lab, vm, controls, output, observer=None, restart=None):
    def observe(stage):
        if observer is not None:
            observer(stage)

    pin = json.loads(Path(vm["broker_pin"]).read_text())
    target = dict(
        ssh_config=str(
            Path(lab.config["audit_controller"]).parent / (vm["name"] + ".conf")
        ),
        known_hosts=lab.config["known_hosts"],
    )
    state = Path(lab.config["controller"])
    deadline = time.monotonic() + 180
    while True:
        installed = json.loads(
            lab.ssh(vm, "/opt/server-guardian-hardlinks/sg-controls catalog").stdout
        )
        hashes = {c["control_id"]: digest(c) for c in installed}
        if all(hashes.get(c.id) == c.hash for c in controls):
            break
        if time.monotonic() > deadline:
            raise RuntimeError("Installed catalog differs from maintained source")
        time.sleep(3)
    def reboot():
        if restart is None:
            lab.down(vm)
            lab.up(vm)
        else:
            restart(lab, vm)

    entries = []
    observe("native_baseline")
    # All five resources are independent; one pair of boots proves every file.
    # Fixtures deliberately disagree with each desired value, even if the OS
    # default would otherwise mask a file-loading failure.
    for control in controls:
        entry = dict(
            control=control,
            tx=str(uuid4()),
            baseline=0 if control.desired else 1,
            fixture="/etc/sysctl.d/zzz-sg-lab-baseline-" + control.id + ".conf",
        )
        entries.append(entry)

    def run(entry, action, expected="any"):
        return remote(
            target,
            state,
            pin,
            entry["control"],
            entry["tx"],
            action,
            "c" * 64,
            expected,
        )

    for entry in entries:
        entry["native"] = run(entry, "status")["result"]["value_after"]
        if entry["native"] != entry["control"].desired:
            entry["baseline"] = entry["native"]
        if lab.ssh(
            vm, "test ! -e " + shlex.quote(entry["fixture"]), check=False
        ).returncode:
            raise RuntimeError("A previous fixture requires recovery before a new test")
    for entry in entries:
        control = entry["control"]
        baseline = entry["baseline"]
        code = (
            "import os; f=os.open("
            + repr(entry["fixture"])
            + ",os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o644); os.write(f,"
            + repr((control.parameter + "=" + str(baseline) + "\n").encode())
            + "); os.fsync(f); os.close(f)"
        )
        lab.ssh(vm, "sudo python3 -c " + shlex.quote(code))
        lab.ssh(vm, "sudo sysctl -qw " + control.parameter + "=" + str(baseline))
        entry["before"] = run(entry, "status")
        entry["applied"] = run(entry, "apply", baseline)
        assert entry["applied"]["result"]["persistence"]["file_matches"]
        entry["repeated"] = run(entry, "apply", baseline)
    observe("applied_and_repeated")
    reboot()
    deadline = time.monotonic() + 90
    while lab.ssh(
        vm,
        "systemctl is-active --quiet server-guardian-persistence.service",
        check=False,
    ).returncode:
        if time.monotonic() > deadline:
            raise RuntimeError("Persistent startup service did not complete")
        time.sleep(2)
    observe("after_apply_reboot")
    for entry in entries:
        entry["booted"] = run(entry, "status", entry["baseline"])
        assert entry["booted"]["result"]["persistence"]["verified_after_reboot"]
        entry["rollback"] = run(entry, "rollback", entry["baseline"])
        assert entry["rollback"]["result"]["persistence"]["reboot_required"]
    observe("rollback_pending_reboot")
    reboot()
    deadline = time.monotonic() + 90
    while lab.ssh(
        vm,
        "systemctl is-active --quiet server-guardian-persistence.service",
        check=False,
    ).returncode:
        if time.monotonic() > deadline:
            raise RuntimeError("Persistent startup service did not complete")
        time.sleep(2)
    observe("after_rollback_reboot")
    for entry in entries:
        control = entry["control"]
        baseline = entry["baseline"]
        tx = entry["tx"]
        restored = run(entry, "status", baseline)
        assert (
            restored["result"]["phase"] == "restored"
            and restored["result"]["value_after"] == baseline
        )
        assert restored["result"]["persistence"]["restoration_verified_after_reboot"]
        local = json.loads(
            lab.ssh(
                vm,
                "sudo /opt/server-guardian-hardlinks/sg-controls recover "
                + tx
                + " --confirm",
            ).stdout
        )
        from control_broker import verify_receipt

        verify_receipt(local, pin)
        record = dict(
            machine=vm["name"],
            control=control.declaration,
            native_before_fixture=entry["native"],
            fixture=entry["fixture"],
            before=entry["before"],
            applied=entry["applied"],
            repeated=entry["repeated"],
            booted=entry["booted"],
            rollback=entry["rollback"],
            restored=restored,
            recovery=local,
        )
        lab.ssh(
            vm,
            "sudo rm -- "
            + shlex.quote(entry["fixture"])
            + " && sudo sysctl -qw "
            + control.parameter
            + "="
            + str(entry["native"]),
        )
        record["fixture_removed"] = True
        (output / (vm["name"] + "-" + control.id + ".json")).write_text(
            json.dumps(record, indent=2)
        )
        print(
            vm["name"],
            control.id,
            "PASS persistent file overrides fixture after reboot; rollback verified after second reboot",
            flush=True,
        )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--manifest", required=True, type=Path)
    p.add_argument("--control", action="append")
    args = p.parse_args()
    lab = Lab(args.manifest)
    catalog = Catalog()
    controls = (
        [catalog.lookup(c) for c in args.control] if args.control else catalog.controls
    )
    assert all(c.declaration["scope"] == "persistent" for c in controls)
    output = lab.root / "results" / ("persistence-" + str(uuid4()))
    output.mkdir(parents=True)
    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = [
            pool.submit(verify_machine, lab, vm, controls, output)
            for vm in lab.config["vms"]
        ]
        for future in futures:
            future.result()
    records = [json.loads(path.read_text()) for path in sorted(output.glob("*.json"))]
    (output / "homologation.json").write_text(json.dumps(records, indent=2))
    from collect_homologation import collect

    collect(
        output / "homologation.json",
        output / "reviewable-homologation",
        control_ids=[c.id for c in controls],
    )
    print(output, flush=True)


if __name__ == "__main__":
    main()
