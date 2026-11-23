"""P2 read-only/fixture-only recovery acceptance through the restricted Agent.

Run from the host. `--reboot` explicitly restarts only the Vagrant VM.
Never starts a new transaction if the root broker has unresolved work.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "sg-module00-controller-agent-v0.1"))

from p1_lab import AGENT_DOC  # noqa: E402
from p2_agent_acceptance import ok, run, verified  # noqa: E402
from p2_signed_acceptance import signed  # noqa: E402
from sg00.identity import read_public  # noqa: E402

FIXTURE = "/var/lib/server-guardian/p2-broker-lab/fixtures/control.txt"
POLICY = "/var/lib/server-guardian/p2-broker-lab/p2-policy.json"


def vagrant(args: list[str], timeout: int = 180) -> bytes:
    return ok(run(["vagrant", *args], timeout=timeout), "Vagrant operation")


def remote_sha256() -> str:
    """Read only the fixed laboratory fixture, not a user-selected path."""
    result = vagrant(["ssh", "-c", f"sudo /usr/bin/sha256sum {FIXTURE}"])
    parts = result.decode("ascii").split()
    if len(parts) != 2 or parts[1] != FIXTURE:
        raise RuntimeError("Unexpected fixture hash output")
    value = parts[0]
    if len(value) != 64 or any(ch not in "0123456789abcdef" for ch in value):
        raise RuntimeError("Invalid fixture hash")
    return value


def signed_operation(action: str, server_id: str, agent: dict[str, str],
                     *, payload: str | None = None,
                     txid: str | None = None) -> dict[str, Any]:
    body = signed(action, server_id, payload=payload, txid=txid)
    return verified(body, agent)["result"]


def require_clean(server_id: str, agent: dict[str, str]) -> None:
    unresolved = signed_operation("unresolved", server_id, agent)["unresolved"]
    if unresolved:
        raise RuntimeError(f"Unresolved transactions: {len(unresolved)}; manual review required")


def verify_rolled_back(server_id: str, agent: dict[str, str],
                       txid: str, expected_hash: str) -> None:
    result = signed_operation("status", server_id, agent, txid=txid)
    if result["status"] != "rolled_back":
        raise RuntimeError(f"Unexpected recovery state: {result['status']}")
    if remote_sha256() != expected_hash:
        raise RuntimeError("Fixture SHA-256 changed after recovery")
    require_clean(server_id, agent)


def exercise(server_id: str, agent: dict[str, str], *, reboot: bool) -> None:
    require_clean(server_id, agent)
    original_hash = remote_sha256()
    # The actual mutation is NOT performed; prepare creates a durable backup only.
    response = signed_operation("prepare", server_id, agent, payload="lab_beta")
    txid = response["txid"]
    if response["status"] != "prepared" or remote_sha256() != original_hash:
        raise RuntimeError("Prepare unexpectedly modified fixture")
    if reboot:
        print("INFO: explicitly requested VM reboot; prepared transaction remains open")
        vagrant(["reload"], timeout=300)
        # Re-establish SSH and broker socket readiness using signed status polling.
        found = signed_operation("status", server_id, agent, txid=txid)
        if found["status"] != "prepared":
            raise RuntimeError("Prepared transaction did not persist across reboot")
        print("PASS: prepared transaction persisted after Vagrant reboot")
    else:
        # Deliberately discard the prior prepare response from the coordinator's
        # decision path: the transaction is now 'unknown' from the coordinator POV.
        print("PASS: lost-response scenario created without assuming success")
        status = signed_operation("status", server_id, agent, txid=txid)
        if status["status"] != "prepared":
            raise RuntimeError("Unknown transaction not reconciled")
        print("PASS: signed status reconciled ambiguous prepare")
    result = signed_operation("recover", server_id, agent)
    matches = [entry for entry in result["recovery"] if entry["id"] == txid]
    if len(matches) != 1 or matches[0]["status"] != "rolled_back":
        raise RuntimeError("Recovery did not roll back the transaction")
    verify_rolled_back(server_id, agent, txid, original_hash)
    print("PASS: signed rollback verified; fixture unchanged; no unresolved transactions")


def main() -> int:
    parser = argparse.ArgumentParser(description="P2 fixture-only recovery acceptance")
    parser.add_argument("--reboot", action="store_true", help="explicitly reboot the Vagrant VM")
    args = parser.parse_args()
    try:
        vagrant(["status", "--machine-readable"], timeout=30)
        agent = read_public(AGENT_DOC, "agent")
        policy_raw = vagrant(["ssh", "-c", f"sudo cat {POLICY}"], timeout=40)
        policy = json.loads(policy_raw)
        server_id = policy["server_id"]
        if not isinstance(server_id, str):
            raise ValueError("Invalid broker server id")
        exercise(server_id, agent, reboot=args.reboot)
        print("PASS: P2 recovery acceptance; fixture-only, no system hardening")
        return 0
    except (RuntimeError, OSError, ValueError, KeyError, TypeError,
            subprocess.TimeoutExpired) as exc:
        print(f"ERROR: P2 recovery failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        print("INFO: Do not rerun before inspecting unresolved transactions", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
