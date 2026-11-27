"""Fresh native coverage of the maintained catalog, using existing lab executors."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools"), str(ROOT / "lab"),
               str(ROOT / "sg-module00-controller-agent-v0.1")]
from control_catalog import Catalog
from fresh_install_acceptance import command
from isolated_controls import Matrix, assert_disk_baseline
from manage import Lab
from persistence_acceptance import verify_machine
from rocky_qualification import RockyMatrix
from sg00.identity import read_public


def run(args):
    controller = args.controller_state.resolve()
    trusted = json.loads((ROOT / "controls/homologation/trusted-lab.json").read_text())
    if read_public(controller / "identity.json", "controller") != trusted["controller"]:
        raise ValueError("Use the already pinned lab Controller; do not replace trust silently")
    matrix = RockyMatrix(args) if args.distribution == "rocky" else Matrix(args)
    context = None
    passed = False
    try:
        if args.distribution == "rocky":
            unused_controller = matrix.controller
            matrix.controller = controller
            shutil.rmtree(unused_controller)
            context = matrix.provision("catalog")
        else:
            context = matrix.provision("catalog", name="qual-" + args.distribution,
                                       controller_state=controller)
        matrix.install_api(context)
        lab, vm = context["lab"], context["vm"]
        if args.distribution == "rocky":
            packages = command(lab, vm, "rpm -qa | sort")
            (context["public"] / "packages.txt").write_text(packages)
            (context["public"] / "dependency-fingerprint.json").write_text(json.dumps(dict(
                packages_sha256=hashlib.sha256(packages.encode()).hexdigest(),
                reference_release=command(lab, vm, "readlink /opt/server-guardian-reference/current").strip()), indent=2))
        lab.config.update(controller=str(controller),
                          audit_controller=str(context["private"] / "controller"))
        vm["broker_pin"] = str(context["private"] / "pin.json")
        shutil.copy2(context["private"] / "admin.conf", context["private"] / (vm["name"] + ".conf"))
        controls = Catalog().controls
        original = {c.parameter: int(command(lab, vm, "sudo sysctl -n " + c.parameter)) for c in controls}

        def observe(label):
            matrix.observe(context, label)
            shutil.copyfile(context["flow"].root / "audit.json", context["public"] / (label + "-audit.json"))

        output = context["public"] / "persistence"
        output.mkdir()
        verify_machine(lab, vm, controls, output, observer=observe)
        lab.down(vm)
        lab.up(vm)
        observe("native_after_fixture_removal")
        for parameter, before in original.items():
            if int(command(lab, vm, "sudo sysctl -n " + parameter)) != before:
                raise ValueError("Native value not restored: " + parameter)
        assert_disk_baseline(lab, vm)
        alias = args.alias
        records = []
        for path in sorted(output.glob("*.json")):
            record = json.loads(path.read_text())
            record.update(runner_machine=record["machine"], machine=alias)
            records.append(record)
        if {r["control"]["control_id"] for r in records} != {c.id for c in controls}:
            raise ValueError("Incomplete native control coverage")
        (matrix.root / "records.json").write_text(json.dumps(records, indent=2) + "\n")
        for source, destination in [("pin.json", "broker-pin.json"), ("agent.json", "agent-public.json")]:
            shutil.copyfile(context["private"] / source, context["public"] / destination)
        shutil.copyfile(controller / "identity.json", context["public"] / "controller-public.json")
        matrix.rows.append(dict(scenario="native_catalog_homologation", status="passed", alias=alias,
                                controls=[c.id for c in controls], reboots=3,
                                native_values=original, reports=str(context["public"].relative_to(matrix.root)),
                                scope="Five independent resources in one combined batch on a fresh OS; not every subset/permutation"))
        matrix.save()
        passed = True
        print(alias + " PASS all controls, real reboots, API, local recovery and native restoration", flush=True)
    finally:
        matrix.save()
        if context is not None:
            if passed or args.distribution == "rocky":
                matrix.dispose(context)
            else:
                context["lab"].down(context["vm"])
        else:
            for manifest in matrix.root.glob("cases/*/private/*/lab.json"):
                partial = Lab(manifest)
                for vm in partial.config["vms"]:
                    partial.down(vm)
        matrix.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lab", action="store_true")
    parser.add_argument("--distribution", choices=["noble", "jammy", "debian", "rocky"], required=True)
    for name in ["base-manifest", "artifact", "wheelhouse", "image-cache", "output", "controller-state"]:
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--alias", required=True)
    args = parser.parse_args()
    args.resume = False
    if not args.lab:
        parser.error("Disposable lab VMs only; --lab required")
    if not args.alias or not all(c.isalnum() or c in "-_" for c in args.alias):
        parser.error("Invalid lab alias")
    run(args)


if __name__ == "__main__":
    main()
