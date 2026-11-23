"""Host-only fixture acceptance: signed P2 SSH -> socket -> root receipt."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess
import sys

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE / "sg-module00-controller-agent-v0.1"))
sys.path.insert(0, str(BASE / "tools"))

from p2_agent_acceptance import ok, ssh, verified
from p2_signed_acceptance import signed
from p1_lab import AGENT_DOC, signed_exchange
from sg00.identity import read_public
from p2_execution_receipts import verify_receipt


def run(*command: str) -> bytes:
    result = subprocess.run(command, capture_output=True, cwd=BASE,
                            timeout=180, check=False)
    if result.returncode:
        raise RuntimeError(f"{command}: exit={result.returncode} "
                           f"stdout={result.stdout.decode(errors='replace')[-1000:]} "
                           f"stderr={result.stderr.decode(errors='replace')[-1000:]}")
    return result.stdout.strip()


def main() -> int:
    try:
        run("vagrant", "rsync")
        print(run("vagrant", "ssh", "-c", "sudo bash /vagrant/provisioning/13-p2-receipt-socket.sh").decode())
        agent = read_public(AGENT_DOC, "agent")
        policy = json.loads(run("vagrant", "ssh", "-c", "sudo cat /var/lib/server-guardian/p2-broker-lab/p2-policy.json"))
        broker = policy["server_id"]
        broker_pub = json.loads(run("vagrant", "ssh", "-c", "sudo /opt/server-guardian/agent-venv/bin/python /opt/server-guardian/p2-broker/p2_attested_gateway.py public"))
        # Lab pinning from the trusted Vagrant admin channel only.
        verified(signed("unresolved", broker), agent)
        prepare = verified(signed("prepare", broker, payload="lab_alpha"), agent)
        txid = prepare["result"]["txid"]
        body = signed("apply", broker, payload="lab_alpha", txid=txid)
        response = verified(body, agent)
        receipt = response.get("broker_receipt")
        if not isinstance(receipt, dict):
            raise RuntimeError("Agent did not transport broker receipt")
        expected = {key: value for key, value in receipt.items()
                    if key not in {"schema", "issuer", "outcome", "signature"}}
        expected["authorization_id"] = json.loads(body)["request_id"]
        expected["transaction_id"] = txid
        expected["server_id"] = broker
        expected["controller_id"] = policy["controller_id"]
        expected["operation"] = "modify"
        expected["path"] = "/var/lib/server-guardian/p2-broker-lab/fixtures/control.txt"
        expected["after_sha256"] = hashlib.sha256(b"broker=alpha\n").hexdigest()
        if not verify_receipt(receipt, broker_pub, expected):
            raise RuntimeError("Broker receipt signature invalid")
        if receipt["authorization_id"] != json.loads(body)["request_id"]:
            raise RuntimeError("Authorization ID mismatch")
        if receipt["transaction_id"] != txid or receipt["server_id"] != broker:
            raise RuntimeError("Receipt transaction/server mismatch")
        print("PASS: authorized fixture commit has broker-signed receipt via Agent SSH")
        replay = ssh(body)
        if replay.returncode == 0:
            raise RuntimeError("Replay unexpectedly accepted")
        print("PASS: replay denied")
        if signed_exchange()["status"] != "success":
            raise RuntimeError("P1 audit regression")
        print("PASS: P1 signed audit preserved")
        if verified(signed("unresolved", broker), agent)["result"]["unresolved"]:
            raise RuntimeError("Unresolved broker transactions")
        print("SG00_P2_RECEIPT_SOCKET=PASS fixture_only=yes authorization_verified=fixture_only")
        return 0
    except (ValueError, KeyError, RuntimeError, OSError,
            subprocess.TimeoutExpired) as exc:
        print(f"SG00_P2_RECEIPT_SOCKET=FAIL reason={exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
