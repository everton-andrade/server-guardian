"""Verify anti-replay SQLite persistence across an explicit Vagrant VM reboot.

Host-only acceptance test. The guest is restarted, but no hardening is applied.
The registered Agent key, Controller key and SSH known_hosts remain unchanged.
"""
from __future__ import annotations

import json
import shlex
import sqlite3
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from server_guardian_core.canonical import canonical_json
from sg00.identity import read_public
from sg00.security import RejectedRequest, request_new, verify_response

from remote_security import PUBLIC, ROOT, STATE, _remote, _ssh_args

DB_PATH = "/home/vagrant/.local/state/server-guardian-agent/replay.sqlite3"


class AcceptanceFailure(Exception):
    """Acceptance test could not establish its security assertion."""


def checked_remote(request_bytes: bytes) -> bytes:
    """Send exactly one signed Agent request and return its raw signed reply."""
    result = _remote(request_bytes)
    if result.returncode != 0:
        raise AcceptanceFailure("Initial signed audit rejected by Agent")
    if not result.stdout.strip():
        raise AcceptanceFailure("Initial signed audit returned no response")
    return result.stdout.strip()


def record_count(request_id: str) -> int:
    """Inspect a single anti-replay row, read-only, over pinned-host-key SSH."""
    # The request id is produced by UUID4, never taken from shell input.
    script = (
        "import json, sqlite3; "
        f"db = sqlite3.connect('file:{DB_PATH}?mode=ro', uri=True); "
        "db.execute('PRAGMA query_only=ON'); "
        "row = db.execute('SELECT COUNT(*) FROM seen WHERE request_id=?', "
        f"({request_id!r},)).fetchone(); "
        "print(json.dumps({'count': row[0]})); db.close()"
    )
    ssh = _ssh_args()[:-1]
    ssh.append("python3 -c " + shlex.quote(script))
    result = subprocess.run(ssh, capture_output=True, text=True, timeout=35)
    if result.returncode != 0:
        raise AcceptanceFailure("Unable to read the replay database over SSH")
    try:
        document = json.loads(result.stdout)
        count = document["count"]
    except (ValueError, KeyError, TypeError) as exc:
        raise AcceptanceFailure("Invalid anti-replay database inspection result") from exc
    if type(count) is not int or count not in (0, 1):
        raise AcceptanceFailure("Invalid replay record count")
    return count


def reboot_guest() -> None:
    """Restart only the Vagrant guest, without rerunning provisioners."""
    print("INFO: restarting the Vagrant Ubuntu guest (no provisioning)", flush=True)
    result = subprocess.run(
        ["vagrant", "reload", "--no-provision"],
        cwd=ROOT, check=False, timeout=300,
    )
    if result.returncode != 0:
        raise AcceptanceFailure("Vagrant reload failed; inspect guest state")


def assert_replay_after_reboot(payload: bytes, expires_at: datetime) -> None:
    """Differentiate a true replay rejection from mere timestamp expiry."""
    now = datetime.now(timezone.utc)
    if now >= expires_at:
        print("INCONCLUSIVE: request expired during reboot; DB persisted but "
              "a replay rejection cannot be distinguished from expiry")
        raise AcceptanceFailure("Reboot exceeded request validity window")

    result = _remote(payload)
    # Check rejection reason: generic nonzero is insufficient proof of anti-replay.
    if result.returncode == 0 or result.stdout.strip():
        raise AcceptanceFailure("Replayed request unexpectedly accepted")
    if b"Replay detected" not in result.stderr:
        raise AcceptanceFailure("Rejection did not identify replay protection")
    print("PASS: replay rejected explicitly after VM reboot")


def run() -> None:
    agent = read_public(PUBLIC / "agent-public.json", "agent")
    if not (STATE / "private.key").is_file():
        raise AcceptanceFailure("Controller not bootstrapped")
    request = request_new(STATE, agent)
    payload = canonical_json(request)
    verified = verify_response(checked_remote(payload), request, agent)
    if verified["status"] != "success":
        raise AcceptanceFailure("Pre-reboot audit did not succeed")
    print("PASS: pre-reboot signed audit verified")

    request_id = str(request.request_id)
    if record_count(request_id) != 1:
        raise AcceptanceFailure("Anti-replay record not found before reboot")
    print("PASS: anti-replay record exists before reboot")

    reboot_guest()
    if record_count(request_id) != 1:
        raise AcceptanceFailure("Anti-replay record lost after reboot")
    print("PASS: anti-replay SQLite record persisted after reboot")

    # Fresh signed audit establishes that the pinned SSH host and Agent key
    # still work after reboot, without re-enrollment or trust-on-first-use.
    fresh = request_new(STATE, agent)
    response = verify_response(checked_remote(canonical_json(fresh)), fresh, agent)
    if response["status"] != "success":
        raise AcceptanceFailure("Post-reboot audit did not succeed")
    print("PASS: fresh signed audit verified after reboot")
    assert_replay_after_reboot(payload, request.expires_at)
    print("PASS: reboot persistence acceptance completed without hardening")


def main() -> int:
    try:
        run()
        return 0
    except (AcceptanceFailure, RejectedRequest, OSError, ValueError,
            sqlite3.Error, subprocess.TimeoutExpired) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
