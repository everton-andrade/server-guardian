"""End-to-end, read-only concurrency acceptance checks for the Ubuntu lab.

Runs on the host. Requires the existing v0.3 enrollment and remote_security.py.
Does not restart services or change the guest configuration. Audit requests
will, by design, add entries to the Agent's persistent anti-replay database.
"""
from __future__ import annotations

import concurrent.futures
import subprocess
import sys
from dataclasses import dataclass

from server_guardian_core.canonical import canonical_json
from sg00.identity import read_public
from sg00.security import RejectedRequest, request_new, verify_response

from remote_security import PUBLIC, STATE, _remote

CONCURRENT = 6


@dataclass(frozen=True)
class Exchange:
    """One SSH execution, never including request/response secrets in logs."""

    request: object
    completed: subprocess.CompletedProcess[bytes]


def send(request: object) -> Exchange:
    return Exchange(request, _remote(canonical_json(request)))


def parallel(requests: list[object]) -> list[Exchange]:
    """Start competing SSH/Agent processes, then gather all their results."""
    with concurrent.futures.ThreadPoolExecutor(max_workers=CONCURRENT) as pool:
        return list(pool.map(send, requests))


def assert_success(exchange: Exchange, agent: dict[str, str]) -> None:
    completed = exchange.completed
    if completed.returncode != 0 or not completed.stdout.strip():
        raise AssertionError("Signed audit failed under concurrency")
    response = verify_response(completed.stdout.strip(), exchange.request, agent)
    if response["status"] != "success":
        raise AssertionError("Audit returned non-success status")


def assert_replay(exchange: Exchange) -> None:
    completed = exchange.completed
    if completed.returncode == 0 or completed.stdout.strip():
        raise AssertionError("Duplicate request was accepted or returned data")
    if b"Replay detected" not in completed.stderr:
        raise AssertionError("Duplicate rejected for a reason other than replay")
    if b"Traceback" in completed.stderr:
        raise AssertionError("Agent leaked a traceback")


def test_same_request(agent: dict[str, str]) -> None:
    """SQLite must atomically claim exactly one copy of an identical request."""
    request = request_new(STATE, agent)
    results = parallel([request] * CONCURRENT)
    winners = [item for item in results if item.completed.returncode == 0]
    if len(winners) != 1:
        raise AssertionError(
            f"Expected exactly one accepted request; got {len(winners)}"
        )
    assert_success(winners[0], agent)
    for item in results:
        if item is not winners[0]:
            assert_replay(item)
    print(f"PASS: {CONCURRENT} simultaneous duplicates -> one success, "
          f"{CONCURRENT - 1} explicit replay rejections")


def test_independent_requests(agent: dict[str, str]) -> None:
    """Distinct signed requests must not compete for a logical request ID."""
    requests = [request_new(STATE, agent) for _ in range(CONCURRENT)]
    if len({str(item.request_id) for item in requests}) != CONCURRENT:
        raise AssertionError("Request identifiers were not unique")
    results = parallel(requests)
    for item in results:
        assert_success(item, agent)
    print(f"PASS: {CONCURRENT} independent simultaneous audits verified")


def test_failure_isolation(agent: dict[str, str]) -> None:
    """An invalid signed message must not invalidate healthy requests."""
    valid = [request_new(STATE, agent) for _ in range(CONCURRENT - 1)]
    invalid = request_new(STATE, agent)
    # Tamper *after* signing. The valid nonce format remains intact.
    invalid = invalid.model_copy(update={"nonce": "0" * 48})
    mixed = parallel([*valid, invalid])
    for item in mixed[:-1]:
        assert_success(item, agent)
    failed = mixed[-1].completed
    if failed.returncode == 0 or failed.stdout.strip():
        raise AssertionError("Invalid signature accepted")
    if b"Invalid controller signature" not in failed.stderr:
        raise AssertionError("Invalid signature not explicitly identified")
    if b"Traceback" in failed.stderr:
        raise AssertionError("Agent leaked a traceback")

    # A rejected request must not poison the shared replay database.
    assert_success(send(request_new(STATE, agent)), agent)
    print("PASS: invalid request isolated from concurrent legitimate audits")
    print("PASS: fresh signed audit succeeds after concurrent rejection")


def run() -> None:
    if not (STATE / "private.key").is_file():
        raise RuntimeError("Controller identity missing; run ./lab.sh bootstrap")
    agent = read_public(PUBLIC / "agent-public.json", "agent")
    test_same_request(agent)
    test_independent_requests(agent)
    test_failure_isolation(agent)
    print("PASS: concurrency and failure isolation without hardening")


def main() -> int:
    try:
        run()
        return 0
    except (AssertionError, RuntimeError, OSError, ValueError,
            RejectedRequest, subprocess.TimeoutExpired) as error:
        print(f"FAIL: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
