"""Module 00 acceptance: SSH failure handling and signed response evidence.

Runs on the host against the existing v0.3 Ubuntu Agent. No hardening,
restarts, sudo, privilege changes or guest configuration modifications.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

from server_guardian_core.canonical import canonical_json
from sg00.controller import exchange
from sg00.identity import read_public
from sg00.security import RejectedRequest, request_new, verify_response

from remote_security import PUBLIC, STATE, _remote, _ssh_args


class AcceptanceFailure(Exception):
    """A security acceptance condition was not met."""


def reject_signed_response(payload: bytes, request: object,
                           agent: dict[str, str], case: str) -> None:
    try:
        verify_response(payload, request, agent)
    except (RejectedRequest, ValueError):
        print(f"PASS: {case}")
    else:
        raise AcceptanceFailure(f"Accepted {case}")


def test_transport_failures(agent: dict[str, str]) -> None:
    """Inject transport faults at the Controller's subprocess boundary."""
    config = PUBLIC / "ssh_config"
    known = PUBLIC / "known_hosts"
    if not config.is_file() or not known.is_file():
        raise AcceptanceFailure("Missing pinned SSH configuration")

    with patch("sg00.controller.subprocess.run", side_effect=subprocess.TimeoutExpired(
        cmd="ssh", timeout=30
    )):
        try:
            exchange(config, known, STATE, agent)
        except RejectedRequest as error:
            if str(error) != "SSH timeout":
                raise AcceptanceFailure("Timeout not classified correctly") from error
        else:
            raise AcceptanceFailure("Timeout treated as successful audit")
    print("PASS: simulated SSH timeout rejected")

    with patch("sg00.controller.subprocess.run", return_value=subprocess.CompletedProcess(
        args=["ssh"], returncode=255, stdout=b"", stderr=b"transport failed"
    )):
        try:
            exchange(config, known, STATE, agent)
        except RejectedRequest:
            pass
        else:
            raise AcceptanceFailure("SSH transport failure treated as success")
    print("PASS: simulated transport disconnect rejected")

    with patch("sg00.controller.subprocess.run", return_value=subprocess.CompletedProcess(
        args=["ssh"], returncode=0, stdout=b'{"truncated":', stderr=b""
    )):
        try:
            exchange(config, known, STATE, agent)
        except RejectedRequest:
            pass
        else:
            raise AcceptanceFailure("Truncated Agent response treated as success")
    print("PASS: truncated transport response rejected")


def test_pinned_host_key() -> None:
    """A missing host key pin must fail, without starting an Agent process."""
    with tempfile.TemporaryDirectory(prefix="sg00-bad-known-hosts-") as directory:
        missing_pin = Path(directory) / "known_hosts"
        missing_pin.write_text("", encoding="ascii")
        args = _ssh_args()
        for index, value in enumerate(args):
            if value.startswith("UserKnownHostsFile="):
                args[index] = f"UserKnownHostsFile={missing_pin}"
                break
        else:
            raise AcceptanceFailure("Strict host pinning was not configured")
        # Replace remote Agent invocation with a harmless command. The
        # connection should be rejected before any remote command executes.
        args[-1] = "true"
        try:
            completed = subprocess.run(
                args, input=b"", capture_output=True, timeout=20, check=False
            )
        except subprocess.TimeoutExpired as error:
            raise AcceptanceFailure("Host identity check timed out") from error
        if completed.returncode == 0:
            raise AcceptanceFailure("SSH accepted an unpinned server")
        if b"Host key verification failed" not in completed.stderr:
            raise AcceptanceFailure("SSH failed for a reason other than unpinned host key")
    print("PASS: unpinned SSH host key rejected")


def capture_signed_evidence(agent: dict[str, str]) -> None:
    """Store a validated public response, detect corruption and request swapping."""
    request = request_new(STATE, agent)
    result = _remote(canonical_json(request))
    if result.returncode != 0 or not result.stdout.strip():
        raise AcceptanceFailure("Live signed Agent audit failed")
    raw = result.stdout.strip()
    verified = verify_response(raw, request, agent)
    if verified["status"] != "success":
        raise AcceptanceFailure("Signed audit did not succeed")
    print("PASS: live signed evidence verified")

    document = json.loads(raw)
    document["result"]["inventory"]["kernel"] = "tampered-value"
    reject_signed_response(json.dumps(document).encode(), request, agent,
                           "tampered evidence signature rejected")
    reject_signed_response(raw[:max(1, len(raw) // 2)], request, agent,
                           "truncated signed evidence rejected")
    independent = request_new(STATE, agent)
    reject_signed_response(raw, independent, agent,
                           "response bound to original request")

    # Evidence consists only of the signed public request/response envelopes.
    # The host's response hash detects accidental or malicious byte changes.
    # SHA-256 alone is NOT authentication: Ed25519 verification is mandatory.
    output = STATE / "acceptance-evidence"
    output.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(output, 0o700)
    destination = output / f"{request.request_id}.json"
    if destination.exists():
        raise AcceptanceFailure("Evidence path collision")
    record = {
        "request": json.loads(canonical_json(request)),
        "response": json.loads(raw),
        "response_sha256": hashlib.sha256(raw).hexdigest(),
    }
    encoded = json.dumps(record, sort_keys=True, indent=2).encode() + b"\n"
    handle = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(handle, "wb") as stream:
        stream.write(encoded)
        stream.flush()
        os.fsync(stream.fileno())

    # Verify the saved document can be independently checked by Controller.
    saved = json.loads(destination.read_bytes())
    stored_response = canonical_json_from_dict(saved["response"])
    expected = hashlib.sha256(stored_response).hexdigest()
    if saved["response_sha256"] != expected:
        raise AcceptanceFailure("Evidence digest mismatch")
    if json.loads(stored_response) != json.loads(raw):
        raise AcceptanceFailure("Saved response differs from the signed response")
    verify_response(stored_response, request, agent)
    altered = stored_response + b" "
    if hashlib.sha256(altered).hexdigest() == saved["response_sha256"]:
        raise AcceptanceFailure("Evidence digest did not detect byte alteration")
    print("PASS: SHA-256 detects modified evidence bytes")
    print(f"PASS: verified signed evidence persisted: {destination}")
    if verified.get("evidence_manifest_hash"):
        print("PASS: response includes signed evidence manifest hash")
    else:
        print("INFO: evidence manifest not enabled in this Agent")


def canonical_json_from_dict(value: dict[str, object]) -> bytes:
    """Use standard JSON only for roundtrip persistence; signature checks model canonicalization."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode("utf-8")


def run() -> None:
    if not (STATE / "private.key").is_file():
        raise AcceptanceFailure("Controller identity missing; run ./lab.sh bootstrap")
    agent = read_public(PUBLIC / "agent-public.json", "agent")
    test_transport_failures(agent)
    test_pinned_host_key()
    capture_signed_evidence(agent)
    print("PASS: transport/evidence acceptance completed without hardening")


def main() -> int:
    try:
        run()
        return 0
    except (AcceptanceFailure, RejectedRequest, OSError, ValueError,
            subprocess.TimeoutExpired) as error:
        print(f"FAIL: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
