"""Verify the bounded GNOME lab dataset with the existing signature verifier."""

import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools"), str(ROOT / "sg-module00-controller-agent-v0.1")]
from lab.isolation_report import verify_documents
from control_catalog import Catalog

PHASES = ["native_baseline", "applied_and_repeated", "after_apply_reboot",
          "rollback_pending_reboot", "after_rollback_reboot", "native_after_fixture_removal"]


def verify(root):
    root = root.resolve()
    checksums = json.loads((root / "files.json").read_text())
    actual = {str(p.relative_to(root)) for p in root.rglob("*") if p.is_file() and p.name != "files.json"}
    if actual != set(checksums):
        raise ValueError("Incomplete checksum coverage")
    for name, digest in checksums.items():
        path = root / name
        if path.is_symlink() or not path.resolve().is_relative_to(root):
            raise ValueError("Unsafe evidence path")
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError("Evidence changed: " + name)
    reports = [json.loads((root / "desktop" / (phase + ".json")).read_text()) for phase in PHASES]
    for phase, report in zip(PHASES, reports):
        if (report["phase"] != phase or report["status"] != "passed_vm_checks" or report["uid"] <= 0
                or report["session"].get("Type") not in {"x11", "wayland"}
                or report["session"].get("Active") != "yes"
                or not report["development"] or not all(v is True for v in report["development"].values())
                or not all(report["network"].get(k) is True for k in ["network_manager", "ethernet_dns", "local_api"])
                or not all(report["printing"].get(k) is True for k in ["cups_job", "virtual_pdf"])
                or report["audio"].get("playback_command") is not True
                or not report["audio"].get("emulated_output", "").startswith("alsa_output.")):
            raise ValueError("Incomplete normal-user desktop checks: " + phase)
        if report["native_security"] != dict(apparmor_kernel_enabled="Y", apparmor_service="active",
                                             apparmor_userns_restriction="1"):
            raise ValueError("Native AppArmor posture changed or disabled")
    boots = [r["boot_id"] for r in reports]
    if (len(set(boots)) != 4 or boots[0] != boots[1] or boots[2] != boots[3]
            or len({r["uid"] for r in reports}) != 1):
        raise ValueError("Expected three real reboots and a stable normal user")
    for phase, boot in zip(PHASES, boots):
        api = json.loads((root / "api" / (phase + ".json")).read_text())
        if (api.get("status") != "passed" or api.get("boot_id") != boot or len(api.get("checks", [])) != 7
                or any(c.get("status") != "passed" for c in api["checks"])
                or len({c["name"] for c in api["checks"]}) != 7):
            raise ValueError("Incomplete HTTP/SQL checks: " + phase)
    records = [json.loads(p.read_text()) for p in sorted((root / "persistence").glob("*.json"))]
    if len(records) != len(Catalog().controls):
        raise ValueError("Incomplete control coverage")
    catalog = {c.id: c.declaration for c in Catalog().controls}
    if {r["control"]["control_id"] for r in records} != set(catalog):
        raise ValueError("Wrong control set")
    for record in records:
        declaration = catalog[record["control"]["control_id"]]
        if (record["control"] != declaration or record.get("fixture_removed") is not True
                or record["booted"]["result"]["persistence"]["verified_after_reboot"] is not True
                or record["restored"]["result"]["phase"] != "restored"
                or record["restored"]["result"]["persistence"]["restoration_verified_after_reboot"] is not True
                or any(record[stage]["control"] != declaration for stage in
                       ["before", "applied", "repeated", "booted", "rollback", "restored", "recovery"])):
            raise ValueError("Incomplete native persistence/rollback evidence")
    controller = json.loads((root / "controller-public.json").read_text())
    trusted = json.loads((ROOT / "controls/homologation/trusted-lab.json").read_text())["controller"]
    if controller != trusted:
        raise ValueError("Unexpected lab Controller identity")
    pin = json.loads((root / "broker-pin.json").read_text())
    agent = json.loads((root / "agent-public.json").read_text())
    documents = [json.loads(p.read_text()) for p in root.rglob("*.json") if p.name != "files.json"]
    receipts, responses, signed_boots = verify_documents(documents, {pin["server_id"]: (pin, controller)}, {agent["id"]: agent})
    restored = json.loads((root / "native-restoration.json").read_text())
    if (receipts < 35 or responses < 6 or len(signed_boots) < 3
            or restored.get("status") != "passed" or restored["before"] != restored["after"]
            or set(restored["before"]) != {c["parameter"] for c in catalog.values()}):
        raise ValueError("Incomplete signed evidence or native restoration")
    return dict(status="passed", scope="GNOME minimal software profile on emulated hardware; not ISO or physical-device certification",
                controls=len(records), reboots=3, desktop_phases=len(reports), api_checks=len(PHASES) * 7,
                broker_receipts=receipts, agent_responses=responses, session_types=sorted({r["session"]["Type"] for r in reports}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    print(json.dumps(verify(parser.parse_args().directory), indent=2))
