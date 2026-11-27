"""Verify exported Rocky lab evidence; signatures do not constitute certification."""

import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools"), str(ROOT / "sg-module00-controller-agent-v0.1")]
from lab.isolation_report import verify_documents
from control_catalog import Catalog

REQUIRED = {
    "fresh_supported_set_combination", "fresh_adversarial", "fresh_group",
    "native_two_vm_controller_agent", "native_password_with_application",
}


def check_summary(summary):
    rows = summary["scenarios"]
    if not rows or any(row.get("status") != "passed" for row in rows):
        raise ValueError("Only completed, successful cases qualify")
    independent = [row for row in rows if row.get("scenario") == "clean_prepared_checkpoint_independent"]
    identifiers = [row.get("control") for row in independent]
    expected = set(summary.get("qualified_control_ids", [c.id for c in Catalog().controls]))
    if len(rows) != len(expected) + len(REQUIRED):
        raise ValueError("Scenario coverage incomplete or duplicated")
    if len(identifiers) != len(set(identifiers)) or set(identifiers) != expected:
        raise ValueError("Independent control matrix incomplete or duplicated")
    if not REQUIRED <= {row.get("scenario") for row in rows}:
        raise ValueError("Required native scenarios are missing")
    if summary["distribution"]["name"] != "rocky":
        raise ValueError("Wrong distribution")


def check_api(document):
    checks = document.get("checks", [])
    if (document.get("status") != "passed" or len(checks) != 7
            or any(check.get("status") != "passed" for check in checks)
            or len({check.get("name") for check in checks}) != 7
            or any(not isinstance(check.get("name"), str) or not check["name"] for check in checks)):
        raise ValueError("Incomplete or inconsistent HTTP/SQL acceptance")


def check_password(folder):
    for filename in ["root-and-user-password-enforced.json", "root-and-user-password-after-boot.json"]:
        data = json.loads((folder / filename).read_text())
        fields = ["below_minimum_rejected_by_native_pam", "rejection_preserved_password",
                  "adequate_password_accepted", "non_root_below_minimum_rejected",
                  "non_root_adequate_password_accepted", "existing_credentials_unchanged"]
        if data.get("status") != "passed" or any(data.get(field) is not True for field in fields):
            raise ValueError("Native password acceptance incomplete")
    for filename, field in [("password-test-account-removed.json", "account_databases_restored_exactly"),
                            ("password-behavior-restored.json", "baseline_password_behavior_restored")]:
        if json.loads((folder / filename).read_text()).get(field) is not True:
            raise ValueError("Password cleanup/behavior proof incomplete")


def verify(root, source=None):
    root = root.resolve()
    checksums = json.loads((root / "files.json").read_text())
    actual_files = {str(path.relative_to(root)) for path in root.rglob("*")
                    if path.is_file() and path.name != "files.json"}
    if actual_files != set(checksums):
        raise ValueError("Evidence checksum coverage incomplete")
    for name, expected in checksums.items():
        path = root / name
        if path.is_symlink() or not path.resolve().is_relative_to(root):
            raise ValueError("Unsafe evidence path")
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError("Evidence content changed: " + name)
    summary = json.loads((root / "matrix.json").read_text())
    sources = json.loads((root / "sources.json").read_text())
    qualified = {Path(name).stem for name in sources if name.startswith("controls/SG-") and name.endswith(".json")}
    if not qualified or qualified != set(summary.get("qualified_control_ids", [])):
        raise ValueError("Qualified controls do not match the payload manifest")
    check_summary(summary)
    for control_id in sorted(qualified):
        records = list((root / "cases" / control_id / "reports").glob("*/persistence/*-" + control_id + ".json"))
        if len(records) != 1:
            raise ValueError("Independent native persistence record missing: " + control_id)
        entry = json.loads(records[0].read_text())
        if entry["control"]["control_id"] != control_id:
            raise ValueError("Independent control record mismatch")
        for phase in ["before", "applied", "repeated", "booted", "rollback", "restored", "recovery"]:
            if entry[phase]["control"] != entry["control"]:
                raise ValueError("Receipt/declaration mismatch")
        if (entry["booted"]["result"]["persistence"]["verified_after_reboot"] is not True
                or entry["restored"]["result"]["phase"] != "restored"
                or entry["restored"]["result"]["persistence"]["restoration_verified_after_reboot"] is not True):
            raise ValueError("Independent boot/recovery proof incomplete")
    pins, agents = {}, {}
    for pinfile in (root / "cases").glob("*/reports/*/broker-pin.json"):
        folder = pinfile.parent
        pin = json.loads(pinfile.read_text())
        controller = json.loads((folder / "controller-public.json").read_text())
        agent = json.loads((folder / "agent-public.json").read_text())
        pins[pin["server_id"]] = (pin, controller)
        agents[agent["id"]] = agent
    pair = json.loads((root / "reports/native-controller-agent/public-identities.json").read_text())
    negative = json.loads((root / "reports/native-controller-agent/native-authorization-negatives.json").read_text())
    reasons = ["replay_refused", "replay_reason_verified", "response_tamper_refused",
               "signature_failure_reason_verified", "unknown_controller_refused",
               "unknown_controller_reason_verified", "broker_key_cannot_run_arbitrary_command"]
    if negative.get("status") != "passed" or any(negative.get(field) is not True for field in reasons):
        raise ValueError("Native authorization rejection proof incomplete")
    pins[pair["broker_pin"]["server_id"]] = (pair["broker_pin"], pair["controller"])
    agents[pair["agent"]["id"]] = pair["agent"]
    documents = [json.loads(path.read_text()) for path in root.rglob("*.json")
                 if path.name not in {"files.json", "verification.json"}]
    receipts, responses, boots = verify_documents(documents, pins, agents)
    api = list((root / "cases").glob("*/reports/*/api/*.json"))
    for path in api:
        check_api(json.loads(path.read_text()))
    for path in (root / "cases").glob("*/reports/*/*-native.json"):
        data = json.loads(path.read_text())
        if data["selinux"] != "Enforcing" or data["crypto_policy"] != "DEFAULT":
            raise ValueError("Unqualified native security policy")
    password = list((root / "cases/password/reports").glob("*/root-and-user-password-enforced.json"))
    if len(password) != 1:
        raise ValueError("Native password evidence missing")
    check_password(password[0].parent)
    if not api or receipts < 35 or responses < 2 or len(boots) < 3:
        raise ValueError("Insufficient native signed/app evidence")
    if source:
        if {c.id for c in Catalog(source / "controls").controls} != qualified:
            raise ValueError("Current catalog differs from the qualified control set")
        for name, expected in sources.items():
            path = source / name
            if not path.resolve().is_relative_to(source.resolve()) or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
                raise ValueError("Source differs from qualified payload: " + name)
    return dict(status="passed", broker_receipts=receipts, agent_responses=responses,
                broker_boot_ids=sorted(boots), api_reports=len(api), api_checks=len(api) * 7,
                trust="Lab identities and records; cryptographic consistency, not independent certification")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--check-source", type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(args.directory, args.check_source), indent=2))


if __name__ == "__main__":
    main()
