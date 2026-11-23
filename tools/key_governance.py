"""Stage 7 acceptance against the existing Ubuntu Vagrant Agent.

Only the Agent's Controller registry is changed. No OS hardening or sudo.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from server_guardian_core.canonical import canonical_json
from sg00.identity import identity_create, read_public
from sg00.security import request_new, verify_response

from governance_security import (AGENT_PYTHON, AGENT_STATE, MODULE, PUBLIC,
                                 ROOT, STATE, check_allowed, run_command)
from remote_security import _remote

KEYS = STATE / 'governance'
ROTATE_FROM = 'stage7-rotatable'
ROTATE_TO = 'stage7-rotated'
REVOKE_NAME = 'secondary-audit'


def command_guest(args: str) -> None:
    run_command(['vagrant', 'ssh', '-c', args])


def export_public(state: Path, name: str) -> Path:
    identity = read_public(state / 'identity.json', 'controller')
    target = PUBLIC / f'governance-{name}.json'
    encoded = (json.dumps(identity, sort_keys=True) + '\n').encode()
    if target.exists() and target.read_bytes() != encoded:
        raise RuntimeError(f'Public identity changed unexpectedly: {name}')
    target.write_bytes(encoded)
    target.chmod(0o644)
    return target


def new_identity(name: str) -> Path:
    location = KEYS / name
    if location.exists():
        raise RuntimeError(f'Existing key directory; refusing overwrite: {name}')
    identity_create(location, 'controller')
    return location


def rotated_identity(old: Path) -> Path:
    old_doc = read_public(old / 'identity.json', 'controller')
    rotated = new_identity(ROTATE_TO)
    new_doc = read_public(rotated / 'identity.json', 'controller')
    new_doc['id'] = old_doc['id']
    content = (json.dumps(new_doc, sort_keys=True) + '\n').encode()
    tmp = rotated / 'identity.json.tmp'
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, 'wb') as stream:
        stream.write(content)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(tmp, rotated / 'identity.json')
    return rotated


def request_rejected(state: Path, agent: dict[str, str], reason: bytes) -> None:
    request = request_new(state, agent)
    result = _remote(canonical_json(request))
    if result.returncode == 0 or result.stdout.strip():
        raise AssertionError('Expected Controller rejection; received success')
    if reason not in result.stderr or b'Traceback' in result.stderr:
        raise AssertionError('Unexpected rejection reason or traceback')


def guest_identity_action(action: str, *, identity: Path | None = None,
                          controller_id: str | None = None) -> None:
    cmd = (f'{AGENT_PYTHON} -m sg00.controllers --state {AGENT_STATE} '
           f'--action {action}')
    if identity:
        file = export_public(identity, identity.name)
        run_command(['vagrant', 'rsync'])
        cmd += f' --public /vagrant/{MODULE}/bootstrap/{file.name}'
        if action == 'enroll':
            cmd += ' --permission audit'
    if controller_id:
        # Validated from a previously verified local identity document.
        cmd += f' --controller-id {controller_id}'
    command_guest(cmd)


def initial(agent: dict[str, str]) -> None:
    secondary = KEYS / REVOKE_NAME
    if not (secondary / 'private.key').is_file():
        raise RuntimeError('Stage 6 identity missing; run security-governance first')
    old = new_identity(ROTATE_FROM)
    guest_identity_action('enroll', identity=old)
    check_allowed('rotatable Controller before rotation', old, agent)

    secondary_id = read_public(secondary / 'identity.json', 'controller')['id']
    guest_identity_action('revoke', controller_id=secondary_id)
    request_rejected(secondary, agent, b'Controller revoked')
    print('PASS: revoked Controller denied despite valid signature')

    new = rotated_identity(old)
    guest_identity_action('rotate', identity=new)
    request_rejected(old, agent, b'Invalid controller signature')
    print('PASS: previous signing key rejected after rotation')
    check_allowed('rotated Controller', new, agent)
    check_allowed('original Controller unaffected', STATE, agent)
    print('PASS: revocation and rotation preserved unrelated Controllers')


def verify(agent: dict[str, str]) -> None:
    secondary = KEYS / REVOKE_NAME
    old = KEYS / ROTATE_FROM
    new = KEYS / ROTATE_TO
    if not all((location / 'private.key').is_file()
               for location in (secondary, old, new)):
        raise RuntimeError('Stage 7 keys not initialized; run security-keys first')
    request_rejected(secondary, agent, b'Controller revoked')
    print('PASS: revoked Controller remains denied')
    request_rejected(old, agent, b'Invalid controller signature')
    print('PASS: old rotated key remains denied')
    check_allowed('rotated Controller', new, agent)
    check_allowed('original Controller', STATE, agent)
    print('PASS: registry persisted; valid Controllers unaffected')


def run(reboot: bool) -> None:
    agent = read_public(PUBLIC / 'agent-public.json', 'agent')
    if not reboot:
        if (KEYS / ROTATE_FROM).exists():
            raise RuntimeError('Stage 7 already initialized; use security-keys-verify')
        # Refresh Agent Python code before modifying registry.
        run_command(['vagrant', 'rsync'])
        command_guest(f'{AGENT_PYTHON} -m pip install --no-deps --force-reinstall '
                      f'/vagrant/{MODULE}')
        initial(agent)
    else:
        # No forced reboot: this command validates state after a reboot the user initiates.
        verify(agent)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('--verify-only', action='store_true')
    args = parser.parse_args()
    try:
        run(args.verify_only)
        return 0
    except (AssertionError, RuntimeError, OSError, ValueError,
            subprocess.TimeoutExpired) as error:
        print(f'FAIL: {error}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
