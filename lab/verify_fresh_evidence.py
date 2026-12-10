"""Verify published laboratory receipts with the existing cryptographic verifiers."""

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "sg-module00-controller-agent-v0.1")]
from control_broker import verify_receipt
from server_guardian_core.canonical import canonical_json
from server_guardian_core.models import ResponseEnvelope
from sg00.identity import read_public, verify
from sg00.evidence_chain import check

REQUIRED = {
    "image_verified",
    "first_ssh",
    "system_dependencies_installed",
    "fresh_agent_installed",
    "first_signed_ssh_audit",
    "hardening_applied",
    "apply_reboot_verified",
    "recovery_requires_reboot",
    "rollback_reboot_verified",
    "agent_update_verified",
    "agent_code_rollback_verified",
    "passed",
}


def walk(value):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from walk(child)
    elif isinstance(value, list):
        for child in value:
            yield from walk(child)


def inspect_case(folder):
    agent = read_public(folder / "agent-public.json", "agent")
    controller = read_public(folder / "controller-public.json", "controller")
    pin = json.loads((folder / "broker-pin.json").read_text())
    events = json.loads((folder / "events.json").read_text())
    if (
        not REQUIRED.issubset({e["stage"] for e in events})
        or events[-1]["stage"] != "passed"
    ):
        raise ValueError("Incomplete lifecycle")
    batch = json.loads((folder / "batch.json").read_text())
    if any(step["status"] != "restored" for step in batch["steps"]):
        raise ValueError("Recovery incomplete")
    broker_count = agent_count = 0
    seen = set()
    boots = set()
    documents = [batch, json.loads((folder / "recovery.json").read_text())]
    for item in walk(documents):
        if "signature" not in item:
            continue
        fingerprint = hashlib.sha256(
            json.dumps(item, sort_keys=True).encode()
        ).hexdigest()
        if fingerprint in seen:
            continue
        seen.add(fingerprint)
        if str(item.get("schema", "")).startswith("sg.controls."):
            result = verify_receipt(item, pin, controller)
            if result.get("boot_id"):
                boots.add(result["boot_id"])
            broker_count += 1
        elif "evidence_manifest_hash" in item and "request_id" in item:
            if item["server_id"] != agent["id"] or not verify(
                canonical_json(
                    ResponseEnvelope.model_validate_json(json.dumps(item), strict=True),
                    omit_signature=True,
                ),
                item["signature"],
                agent,
            ):
                raise ValueError("Invalid Agent signature or identity")
            check(
                item["result"]["evidence_manifest"],
                item["evidence_manifest_hash"],
                item["result"]["inventory"],
                item["request_id"],
                item["server_id"],
                agent,
            )
            agent_count += 1
    if broker_count < 3 or agent_count < 1 or len(boots) < 3:
        raise ValueError("Missing signed receipts or distinct boot evidence")
    return dict(
        case=folder.name,
        status="passed",
        broker_receipts=broker_count,
        agent_responses=agent_count,
        distinct_boot_ids=len(boots),
        trust="Lab public keys supplied separately; not a commercial certification",
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("reports", type=Path)
    a = p.parse_args()
    results = [
        inspect_case(folder)
        for folder in sorted(a.reports.iterdir())
        if folder.is_dir()
    ]
    if len(results) != 3:
        raise ValueError("Three OS cases required")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
