"""Read-only remote security acceptance checks against the existing Vagrant Agent.

Run on the host, never on the guest. Rejects untrusted SSH host keys and
verifies all successful responses against the enrolled Agent's Ed25519 key.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

from server_guardian_core.canonical import canonical_json
from server_guardian_core.models import Operation
from sg00.controller import AGENT_COMMAND
from sg00.identity import identity_create, read_public, sign
from sg00.security import RejectedRequest, request_new, verify_response

ROOT = Path(__file__).resolve().parent.parent
PUBLIC = ROOT / "sg-module00-controller-agent-v0.1" / "bootstrap"
STATE = Path.home() / ".local/state/sg00-controller-lab-v03"


def _ssh_args() -> list[str]:
    config = PUBLIC / "ssh_config"
    known_hosts = PUBLIC / "known_hosts"
    if not config.is_file() or not known_hosts.is_file():
        raise RuntimeError("Missing SSH enrollment; run ./lab.sh bootstrap")
    return [
        "ssh", "-F", str(config.resolve()),
        "-o", "StrictHostKeyChecking=yes",
        "-o", f"UserKnownHostsFile={known_hosts.resolve()}",
        "-o", "GlobalKnownHostsFile=/dev/null",
        "-o", "BatchMode=yes",
        "-o", "ConnectTimeout=10",
        "-o", "NumberOfPasswordPrompts=0",
        "-o", "UpdateHostKeys=no",
        "default", AGENT_COMMAND,
    ]


def _remote(payload: bytes) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        _ssh_args(), input=payload + b"\n", capture_output=True,
        check=False, timeout=35,
    )


def _resign(request: object, state: Path) -> object:
    unsigned = request.model_copy(update={"signature": "pending"})
    return unsigned.model_copy(update={
        "signature": sign(canonical_json(unsigned, omit_signature=True), state),
    })


def _expect_rejection(name: str, payload: bytes) -> None:
    result = _remote(payload)
    if result.returncode == 0 or result.stdout.strip():
        raise AssertionError(f"{name}: Agent accepted or returned data")
    if b"Traceback" in result.stderr:
        raise AssertionError(f"{name}: traceback exposed by Agent")
    print(f"PASS: {name}")


def _test_valid_and_replay(agent: dict[str, str]) -> None:
    request = request_new(STATE, agent)
    payload = canonical_json(request)
    result = _remote(payload)
    if result.returncode != 0:
        raise AssertionError("valid audit was rejected")
    validated = verify_response(result.stdout.strip(), request, agent)
    if validated["status"] != "success":
        raise AssertionError("valid audit did not succeed")
    print("PASS: valid audit + verified Agent signature")

    # A second SSH command creates a new Agent process and SQLite connection.
    _expect_rejection("persistent replay across Agent processes", payload)

    tampered = json.loads(result.stdout)
    tampered["result"]["inventory"]["kernel"] = "forged-kernel"
    try:
        verify_response(json.dumps(tampered).encode(), request, agent)
    except RejectedRequest:
        print("PASS: tampered response rejected by Controller")
    else:
        raise AssertionError("Controller accepted tampered response")


def run() -> None:
    agent = read_public(PUBLIC / "agent-public.json", "agent")
    if not (STATE / "private.key").is_file():
        raise RuntimeError("Missing Controller identity; run ./lab.sh bootstrap")

    _test_valid_and_replay(agent)

    fresh = request_new(STATE, agent)
    invalid_signature = fresh.model_copy(update={"nonce": os.urandom(24).hex()})
    _expect_rejection("invalid signature", canonical_json(invalid_signature))

    expired_at = datetime.now(timezone.utc) - timedelta(minutes=4)
    expired = _resign(fresh.model_copy(update={
        "issued_at": expired_at,
        "expires_at": expired_at + timedelta(seconds=90),
    }), STATE)
    _expect_rejection("expired signed request", canonical_json(expired))

    denied = _resign(fresh.model_copy(update={"operation": Operation.APPLY}), STATE)
    _expect_rejection("signed apply denied", canonical_json(denied))

    wrong_target = _resign(fresh.model_copy(update={"server_id": uuid4()}), STATE)
    _expect_rejection("wrong server denied", canonical_json(wrong_target))

    with tempfile.TemporaryDirectory(prefix="sg00-security-") as name:
        stranger = Path(name)
        identity_create(stranger, "controller")
        stranger_req = request_new(stranger, agent)
        _expect_rejection("unknown Controller denied", canonical_json(stranger_req))

    _expect_rejection("malformed JSON denied", b"{malformed-json")
    print("PASS: remote security checks completed without hardening")


def main() -> int:
    try:
        run()
        return 0
    except (AssertionError, RuntimeError, OSError, ValueError,
            subprocess.TimeoutExpired, RejectedRequest) as error:
        print(f"FAIL: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
