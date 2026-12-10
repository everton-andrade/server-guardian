"""OpenSSH transport with a pinned host key and signed response checking."""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from server_guardian_core.canonical import canonical_json

from .identity import read_public
from .security import RejectedRequest, request_new, verify_response


LEGACY_COMMAND = (
    '/home/vagrant/.sg00-venv/bin/python -m sg00.agent '
    '--state /home/vagrant/.local/state/server-guardian-agent'
)


AGENT_COMMAND = "if command -v sg-audit-agent >/dev/null; then exec sg-audit-agent; else exec " + LEGACY_COMMAND + "; fi"

def exchange(ssh_config: Path, known_hosts: Path, state: Path,
             agent_doc: dict[str, str], *, fleet_inventory: bool = False, fresh_connection: bool = False) -> dict[str, object]:
    request = request_new(state, agent_doc)
    payload = canonical_json(request) + b'\n'
    args = [
        'ssh', '-F', str(ssh_config.resolve()),
        '-o', 'StrictHostKeyChecking=yes',
        '-o', f'UserKnownHostsFile={known_hosts.resolve()}',
        '-o', 'GlobalKnownHostsFile=/dev/null',
        '-o', 'BatchMode=yes',
        '-o', 'ConnectTimeout=10',
        '-o', 'NumberOfPasswordPrompts=0',
        '-o', 'UpdateHostKeys=no',
        'default', ('export SG_FLEET_INVENTORY=1; ' + AGENT_COMMAND
                    if fleet_inventory or os.environ.get('SG_FLEET_INVENTORY') == '1' else AGENT_COMMAND),
    ]
    if fresh_connection:
        args[1:1]=['-o','ControlMaster=no','-o','ControlPath=none','-o','ControlPersist=no']
    try:
        completed = subprocess.run(
            args, input=payload, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, timeout=30, check=False,
        )
    except subprocess.TimeoutExpired as error:
        raise RejectedRequest('SSH timeout') from error
    if completed.returncode != 0:
        raise RejectedRequest('SSH or Agent rejected operation')
    return verify_response(completed.stdout.strip(), request, agent_doc)


def main() -> int:
    parser = argparse.ArgumentParser(description='Server Guardian lab controller')
    parser.add_argument('--state', type=Path, required=True)
    parser.add_argument('--ssh-config', type=Path, required=True)
    parser.add_argument('--known-hosts', type=Path, required=True)
    parser.add_argument('--agent-public', type=Path, required=True)
    args = parser.parse_args()
    try:
        agent = read_public(args.agent_public, 'agent')
        response = exchange(args.ssh_config, args.known_hosts,
                            args.state, agent)
        print(json.dumps(response, sort_keys=True, indent=2))
        return 0
    except (RejectedRequest, OSError, ValueError) as error:
        if isinstance(error, RejectedRequest):
            print(str(error), file=sys.stderr)
        else:
            print('Controller configuration error', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
