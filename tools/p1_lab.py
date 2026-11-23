"""Opt-in P1 dedicated Agent bootstrap and signed SSH acceptance test.

Lab-only: no modifications to the existing Vagrant Controller/Agent state.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MODULE = ROOT / "sg-module00-controller-agent-v0.1"
PUBLIC = MODULE / "bootstrap"
CONTROLLER_STATE = Path.home() / ".local/state/sg00-controller-lab-v03"
P1_STATE = CONTROLLER_STATE / "p1"
SSH_KEY = P1_STATE / "ssh_ed25519"
AGENT_DOC = P1_STATE / "agent-public.json"
VAGRANT_CONFIG = PUBLIC / "ssh_config"
KNOWN_HOSTS = PUBLIC / "known_hosts"
VENV_PYTHON = ROOT / ".controller-venv/bin/python"


class P1Error(RuntimeError):
    """Fail-closed P1 lab error."""


def run(args: list[str], *, input_data: bytes | None = None,
        timeout: int = 120) -> subprocess.CompletedProcess[bytes]:
    try:
        return subprocess.run(
            args, input=input_data, cwd=ROOT, capture_output=True,
            check=False, timeout=timeout,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise P1Error("P1 command failed or timed out") from exc


def require_ok(result: subprocess.CompletedProcess[bytes], label: str) -> bytes:
    if result.returncode:
        raise P1Error(f"{label} failed (exit {result.returncode})")
    return result.stdout.strip()


def initialize_ssh_key() -> None:
    os.umask(0o077)
    P1_STATE.mkdir(parents=True, exist_ok=True, mode=0o700)
    P1_STATE.chmod(0o700)
    public = SSH_KEY.with_suffix(".pub")
    if SSH_KEY.exists() != public.exists():
        raise P1Error("Partial P1 SSH identity; manual recovery required")
    if not SSH_KEY.exists():
        require_ok(run([
            "ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C",
            "sg00-p1-lab", "-f", str(SSH_KEY),
        ]), "SSH key creation")
    if SSH_KEY.is_symlink() or public.is_symlink():
        raise P1Error("Symlink in P1 SSH identity")
    SSH_KEY.chmod(0o600)
    PUBLIC.mkdir(parents=True, exist_ok=True)
    public_dest = PUBLIC / "p1-ssh-public.pub"
    if public_dest.exists() and public_dest.read_bytes() != public.read_bytes():
        raise P1Error("P1 SSH public identity changed")
    public_dest.write_bytes(public.read_bytes())
    public_dest.chmod(0o644)


def signed_exchange(*, remote_command: str | None = None) -> dict[str, object]:
    if not all(p.is_file() for p in (SSH_KEY, VAGRANT_CONFIG, KNOWN_HOSTS,
                                    AGENT_DOC, VENV_PYTHON)):
        raise P1Error("Run ./lab.sh p1-bootstrap first")
    from sg00.identity import read_public
    from sg00.security import request_new, verify_response
    from server_guardian_core.canonical import canonical_json

    agent = read_public(AGENT_DOC, "agent")
    request = request_new(CONTROLLER_STATE, agent)
    ssh_args = [
        "ssh", "-T", "-F", str(VAGRANT_CONFIG.resolve()),
        "-o", "User=sgagent", "-o", "IdentitiesOnly=yes",
        "-o", "IdentityAgent=none", "-i", str(SSH_KEY.resolve()),
        "-o", "StrictHostKeyChecking=yes",
        "-o", f"UserKnownHostsFile={KNOWN_HOSTS.resolve()}",
        "-o", "GlobalKnownHostsFile=/dev/null",
        "-o", "BatchMode=yes", "-o", "UpdateHostKeys=no",
        "-o", "ConnectTimeout=10", "default",
    ]
    if remote_command is not None:
        ssh_args.append(remote_command)
    result = run(ssh_args, input_data=canonical_json(request) + b"\n", timeout=35)
    if remote_command is not None:
        if result.returncode == 0:
            raise P1Error("Security failure: remote command unexpectedly accepted")
        return {"remote_command_denied": True}
    output = require_ok(result, "P1 signed Agent audit")
    return verify_response(output, request, agent)


def bootstrap() -> None:
    if not (CONTROLLER_STATE / "private.key").is_file():
        raise P1Error("Existing v0.3 Controller not enrolled")
    if not VAGRANT_CONFIG.is_file() or not KNOWN_HOSTS.is_file():
        raise P1Error("Host SSH pin missing; run ./lab.sh bootstrap first")
    initialize_ssh_key()
    require_ok(run(["vagrant", "rsync"], timeout=180), "Vagrant rsync")
    require_ok(run([
        "vagrant", "ssh", "-c",
        "sudo /bin/bash /vagrant/provisioning/05-p1-agent.sh",
    ], timeout=240), "P1 Agent installation")
    identity = require_ok(run([
        "vagrant", "ssh", "-c",
        "sudo cat /var/lib/server-guardian/agent-p1/identity.json",
    ]), "P1 Agent public identity")
    agent_doc = json.loads(identity)
    from sg00.identity import read_public
    # Verify with existing strict identity parser, never pin a changed Agent key.
    candidate = P1_STATE / "agent-public.candidate.json"
    candidate.write_text(json.dumps(agent_doc, sort_keys=True) + "\n")
    try:
        read_public(candidate, "agent")
        if AGENT_DOC.exists() and AGENT_DOC.read_bytes() != candidate.read_bytes():
            raise P1Error("P1 Agent identity changed; refusing trust replacement")
        if not AGENT_DOC.exists():
            candidate.replace(AGENT_DOC)
            AGENT_DOC.chmod(0o600)
    finally:
        candidate.unlink(missing_ok=True)
    print("PASS: P1 Agent enrolled; identity pinned independently of legacy Agent")


def verify() -> None:
    result = signed_exchange()
    if result["status"] != "success":
        raise P1Error("P1 audit not successful")
    print("PASS: dedicated Agent signed audit and evidence manifest verified")
    denied = signed_exchange(remote_command="id")
    if not denied["remote_command_denied"]:
        raise P1Error("Remote shell command unexpectedly allowed")
    print("PASS: arbitrary SSH command denied by forced-command policy")
    # Exact root-owned SSH permissions are compatible with sshd while
    # preventing the service account from modifying its authorized key.
    paths = [
        "/opt/server-guardian/agent-home",
        "/opt/server-guardian/agent-home/.ssh",
        "/opt/server-guardian/agent-home/.ssh/authorized_keys",
        "/opt/server-guardian/controller-public.json",
        "/var/lib/server-guardian/agent-p1",
        "/var/lib/server-guardian/agent-p1/private.key",
        "/var/lib/server-guardian/agent-p1/identity.json",
        "/var/lib/server-guardian/agent-p1/controller.json",
    ]
    command = "sudo stat -c '%U:%G:%a' " + " ".join(paths)
    details = require_ok(run([
        "vagrant", "ssh", "-c", command,
    ]), "P1 ownership checks").decode().splitlines()
    expected = [
        "root:root:755", "root:root:755", "root:root:644",
        "root:root:644", "sgagent:sgagent:700",
        "sgagent:sgagent:600", "sgagent:sgagent:600",
        "sgagent:sgagent:600",
    ]
    if details != expected:
        failures = [
            f"{path}: expected {want}, got {got}"
            for path, want, got in zip(paths, expected, details)
            if want != got
        ]
        if len(details) != len(expected):
            failures.append("incomplete P1 ownership output")
        raise P1Error("Unsafe P1 permissions: " + "; ".join(failures))
    print("PASS: root-owned SSH authorization and private Agent state")
    non_writable = paths[:4] + [
        "/opt/server-guardian/agent-venv/bin/python",
        "/usr/local/libexec/sg00-agent-p1",
    ]
    for path in non_writable:
        result = run([
            "vagrant", "ssh", "-c",
            "sudo runuser -u sgagent -- test ! -w " + path,
        ])
        require_ok(result, f"Agent write-protection: {path}")
    uid = require_ok(run([
        "vagrant", "ssh", "-c", "id -u sgagent",
    ]), "P1 UID check").decode()
    if not uid.isdecimal() or int(uid) == 0:
        raise P1Error("Invalid dedicated Agent UID")
    groups = require_ok(run([
        "vagrant", "ssh", "-c", "id -nG sgagent",
    ]), "P1 group check").decode().split()
    forbidden = {"sudo", "adm", "docker", "lxd", "libvirt", "disk", "shadow"}
    if forbidden.intersection(groups):
        raise P1Error("P1 account belongs to privileged group")
    print("PASS: dedicated Agent is non-root, cannot modify installation")
    print(json.dumps({
        "p1_status": "lab_pass", "agent_uid": int(uid),
        "agent_state": details[4],
    }, sort_keys=True))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("bootstrap", "verify"))
    args = parser.parse_args()
    try:
        if args.action == "bootstrap":
            bootstrap()
        else:
            verify()
    except (P1Error, OSError, ValueError, KeyError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
