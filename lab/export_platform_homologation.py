"""Collect completed native runs without changing the homologation validator."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools"), str(ROOT / "sg-module00-controller-agent-v0.1")]
from collect_homologation import collect
from control_catalog import Catalog
from lab.isolation_report import verify_documents
from lab.verify_rocky_qualification import check_api
from release_install import atomic
from validate_homologation import validate

PLATFORMS = {"noble": ("ubuntu", "24.04"), "jammy": ("ubuntu", "22.04"),
             "debian": ("debian", "13"), "rocky": ("rocky", "10.3")}


def copy_reports(source, destination):
    if destination.resolve().is_relative_to(source.resolve()) or source.resolve().is_relative_to(destination.resolve()):
        raise ValueError("Keep public output separate from source reports")
    for path in source.rglob("*"):
        if path.is_symlink() or not path.resolve().is_relative_to(source.resolve()):
            raise ValueError("Unsafe public evidence path")
        if not path.is_file():
            continue
        if path.name in {"credentials.json", "lab.json", "private.key", ".env", "environment"}:
            raise ValueError("Private material in reports")
        if path.suffix not in {".json", ".html", ".txt"}:
            continue
        data = path.read_bytes()
        if b"-----BEGIN PRIVATE KEY-----" in data or b"-----BEGIN OPENSSH PRIVATE KEY-----" in data:
            raise ValueError("Private key in reports")
        output = destination / path.relative_to(source)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(data)


def check_boots(records, api):
    phases = ["applied_and_repeated", "after_apply_reboot", "after_rollback_reboot", "native_after_fixture_removal"]
    if any(not isinstance(api.get(phase), str) or not api[phase] for phase in phases):
        raise ValueError("Missing native application boot evidence")
    if len({api[phase] for phase in phases}) != 4:
        raise ValueError("Three distinct reboots were not observed")
    for record in records:
        for receipt_phase, application_phase in zip(["applied", "booted", "restored"], phases):
            receipt = record[receipt_phase]
            boot = receipt.get("boot_id") or receipt["result"].get("boot_id")
            if boot != api[application_phase]:
                raise ValueError("Signed receipt/application boot mismatch")


def sources(candidate):
    with zipfile.ZipFile(candidate) as archive:
        manifest = json.loads(archive.read("server-guardian/release-manifest.json"))
        selected = {}
        for name, digest in manifest["files"].items():
            if Path(name).is_absolute() or ".." in Path(name).parts:
                raise ValueError("Unsafe candidate path")
            runtime = name.startswith(("tools/", "hardening/", "modules/", "sg-module00-controller-agent-v0.1/")) and name.endswith((".py", ".sh", ".toml"))
            control = name.startswith("controls/SG-") and name.endswith(".json")
            entry = name.startswith("guardian") and name.endswith(".py")
            application = name.startswith("lab/reference_api/") and name.endswith((".py", ".sql", ".lock", ".sh"))
            if "/tests/" not in name and (runtime or control or entry or application):
                data = archive.read("server-guardian/" + name)
                if hashlib.sha256(data).hexdigest() != digest or hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != digest:
                    raise ValueError("Current execution source differs from tested candidate: " + name)
                selected[name] = digest
        return selected


def export(runs, candidate, output):
    if output.resolve().is_relative_to(runs.resolve()) or runs.resolve().is_relative_to(output.resolve()):
        raise ValueError("Keep public output separate from private lab state")
    selected = sources(candidate)
    if output.exists():
        raise FileExistsError(output)
    catalog = Catalog()
    trusted = json.loads((ROOT / "controls/homologation/trusted-lab.json").read_text())
    records, summaries, folders = [], {}, []
    pins, agents, documents, api_reports = {}, {}, [], 0
    digest = hashlib.sha256(candidate.read_bytes()).hexdigest()
    for distribution, platform in PLATFORMS.items():
        case = runs / distribution
        summary = json.loads((case / "summary.json").read_text())
        rows = summary["scenarios"]
        if (summary["artifact_sha256"] != digest or len(rows) != 1
                or rows[0]["status"] != "passed" or rows[0]["reboots"] != 3):
            raise ValueError("Incomplete or mixed native qualification: " + distribution)
        folder = case / rows[0]["reports"]
        if not folder.resolve().is_relative_to(case.resolve()) or folder.is_symlink():
            raise ValueError("Unsafe report folder")
        pin = json.loads((folder / "broker-pin.json").read_text())
        controller = json.loads((folder / "controller-public.json").read_text())
        agent = json.loads((folder / "agent-public.json").read_text())
        if controller != trusted["controller"]:
            raise ValueError("Unpinned Controller")
        alias = rows[0]["alias"]
        if alias in trusted["brokers"] and trusted["brokers"][alias] != pin:
            raise ValueError("Refusing to overwrite existing broker trust")
        if pin["server_id"] in pins or agent["id"] in agents:
            raise ValueError("Guest identity reused across platforms")
        trusted["brokers"][alias] = pin
        pins[pin["server_id"]] = (pin, controller)
        agents[agent["id"]] = agent
        native = json.loads((case / "records.json").read_text())
        if len(native) != len(catalog.controls) or {r["control"]["control_id"] for r in native} != {c.id for c in catalog.controls}:
            raise ValueError("Native controls incomplete")
        for record in native:
            actual = record["applied"]["result"]["platform"]
            if record["machine"] != alias or (actual["ID"], actual["VERSION_ID"]) != platform:
                raise ValueError("Platform/alias does not match native receipts")
            if (record.get("fixture_removed") is not True
                    or record["booted"]["result"]["persistence"]["verified_after_reboot"] is not True
                    or record["restored"]["result"]["persistence"]["restoration_verified_after_reboot"] is not True):
                raise ValueError("Incomplete boot/recovery proof")
        records.extend(native)
        api_boots = {}
        for path in folder.rglob("*.json"):
            if path.is_symlink():
                raise ValueError("Evidence symlink refused")
            document = json.loads(path.read_text())
            documents.append(document)
            if path.parent.name == "api":
                check_api(document)
                api_reports += 1
                api_boots[path.stem] = document.get("boot_id")
        check_boots(native, api_boots)
        journals = list(case.glob("**/private/" + folder.name + "/operation/journal.sqlite"))
        if len(journals) != 1 or journals[0].is_symlink() or not journals[0].resolve().is_relative_to(case.resolve()):
            raise ValueError("Native signed-audit journal missing or ambiguous")
        # Same read-only response extraction as isolation_report; never copy DBs.
        with sqlite3.connect("file:" + str(journals[0]) + "?mode=ro", uri=True) as database:
            responses = [json.loads(row[0]) for row in database.execute(
                "SELECT response FROM observations WHERE response IS NOT NULL")]
        documents.append(responses)
        summary["public_reports"] = distribution + "/reports"
        summaries[distribution] = summary
        folders.append((distribution, folder, native, responses))
    broker_count, agent_count, boots = verify_documents(documents, pins, agents)
    if api_reports != 7 * len(PLATFORMS) or broker_count < 7 * len(records) or agent_count < 6 * len(PLATFORMS):
        raise ValueError("Missing signed or application observations")
    with tempfile.TemporaryDirectory(prefix="sg-native-evidence-") as temporary:
        temporary = Path(temporary)
        controls = temporary / "controls"
        evidence = controls / "homologation"
        evidence.mkdir(parents=True)
        for control in catalog.controls:
            (controls / (control.id + ".json")).write_text(json.dumps(control.declaration))
        (evidence / "trusted-lab.json").write_text(json.dumps(trusted))
        merged = temporary / "records.json"
        merged.write_text(json.dumps(records))
        collected = temporary / "collected"
        collect(merged, collected, controls)
        for path in collected.glob("*.json"):
            shutil.copy2(path, evidence / path.name)
        validate(controls)
        output.mkdir(parents=True)
        for distribution, folder, native, responses in folders:
            destination = output / distribution
            copy_reports(folder, destination / "reports")
            (destination / "reports/signed-agent-audits.json").write_text(json.dumps(responses, indent=2) + "\n")
            (destination / "records.json").write_text(json.dumps(native, indent=2) + "\n")
        result = dict(status="passed", candidate_sha256=digest, platforms=summaries, controls=len(catalog.controls),
                      control_platform_pairs=len(records), broker_receipts=broker_count, agent_responses=agent_count,
                      boot_ids=sorted(boots), api_reports=api_reports, api_checks=api_reports * 7,
                      scope="Fresh VM per platform, five resources together, three real boots; not CIS certification or all combinations")
        (output / "summary.json").write_text(json.dumps(result, indent=2) + "\n")
        (output / "sources.json").write_text(json.dumps(selected, indent=2) + "\n")
        # Publish only the same signatures which passed the unchanged validator.
        atomic(ROOT / "controls/homologation/trusted-lab.json", trusted)
        for path in collected.glob("*.json"):
            atomic(ROOT / "controls/homologation" / path.name, json.loads(path.read_text()))
    validate()
    checksums = []
    for path in sorted(output.rglob("*")):
        if path.is_file():
            checksums.append(hashlib.sha256(path.read_bytes()).hexdigest() + "  " + str(path.relative_to(output)))
    (output / "SHA256SUMS").write_text("\n".join(checksums) + "\n")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ["runs", "candidate", "output"]:
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    result = export(args.runs.resolve(), args.candidate.resolve(), args.output.resolve())
    print(json.dumps({key: result[key] for key in ["status", "control_platform_pairs", "broker_receipts", "agent_responses", "api_checks"]}))


if __name__ == "__main__":
    main()
