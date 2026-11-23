"""Ubuntu 22.04 Stage 6: enroll two test identities; verify permissions via SSH.

Writes only public identities in the Vagrant sync directory and authorization
records in Agent user state. Test private keys stay in host user state.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from server_guardian_core.canonical import canonical_json
from sg00.identity import identity_create, read_public
from sg00.security import request_new, verify_response

from remote_security import PUBLIC, STATE, _remote

ROOT = Path(__file__).resolve().parent.parent
AGENT_STATE = '/home/vagrant/.local/state/server-guardian-agent'
AGENT_PYTHON = '/home/vagrant/.sg00-venv/bin/python'
MODULE = 'sg-module00-controller-agent-v0.1'


def run_command(args: list[str], *, timeout: int = 150) -> None:
    result = subprocess.run(args, cwd=ROOT, capture_output=True, timeout=timeout)
    if result.returncode:
        raise RuntimeError(f'Command failed: {args[0]} (exit {result.returncode})')


def public_identity(name: str) -> tuple[Path, Path]:
    state = STATE / 'governance' / name
    identity_file = state / 'identity.json'
    if not identity_file.exists():
        if state.exists():
            raise RuntimeError('Partial Controller identity; manual recovery needed')
        identity_create(state, 'controller')
    identity = read_public(identity_file, 'controller')
    public_path = PUBLIC / f'governance-{name}.json'
    encoded = (json.dumps(identity, sort_keys=True) + '\n').encode()
    if public_path.exists() and public_path.read_bytes() != encoded:
        raise RuntimeError('Controller public identity changed unexpectedly')
    public_path.write_bytes(encoded)
    public_path.chmod(0o644)
    return state, public_path


def enroll(name: str, permission: str) -> Path:
    state, public_path = public_identity(name)
    run_command(['vagrant', 'rsync'])
    remote = f'/vagrant/{MODULE}/bootstrap/{public_path.name}'
    remote_cmd = (f'{AGENT_PYTHON} -m sg00.controllers '
                  f'--state {AGENT_STATE} --public {remote} '
                  f'--permission {permission}')
    run_command(['vagrant', 'ssh', '-c', remote_cmd])
    return state


def check_allowed(name: str, controller: Path, agent: dict[str, str]) -> None:
    req = request_new(controller, agent)
    result = _remote(canonical_json(req))
    if result.returncode or not result.stdout.strip():
        raise AssertionError(f'{name}: authorized request was rejected')
    response = verify_response(result.stdout.strip(), req, agent)
    if response['status'] != 'success':
        raise AssertionError(f'{name}: non-success response')
    print(f'PASS: {name}: signed audit permitted and Agent signature verified')


def check_denied(name: str, controller: Path, agent: dict[str, str]) -> None:
    req = request_new(controller, agent)
    result = _remote(canonical_json(req))
    if result.returncode == 0 or result.stdout.strip():
        raise AssertionError(f'{name}: unauthorized audit accepted')
    if b'Controller permission denied' not in result.stderr:
        raise AssertionError(f'{name}: denial reason was not permission policy')
    print(f'PASS: {name}: signed audit rejected by individual permissions')


def run() -> None:
    if not (STATE / 'private.key').exists():
        raise RuntimeError('Missing original Controller; run ./lab.sh bootstrap')
    agent = read_public(PUBLIC / 'agent-public.json', 'agent')
    # Sync modified Agent code before reinstalling it on the guest.
    run_command(['vagrant', 'rsync'])
    # Reinstall only this Python package; no SSH/firewall/kernel changes.
    run_command(['vagrant', 'ssh', '-c',
                 f'{AGENT_PYTHON} -m pip install --no-deps --force-reinstall '
                 f'/vagrant/{MODULE}'], timeout=180)
    second = enroll('secondary-audit', 'audit')
    restricted = enroll('restricted-none', 'none')
    check_allowed('original Controller', STATE, agent)
    check_allowed('secondary Controller', second, agent)
    check_denied('restricted Controller', restricted, agent)
    check_allowed('original Controller after denial', STATE, agent)
    print('PASS: multiple Controllers, permission separation, legacy migration')
    print('INFO: revocation and key rotation are reserved for Stage 7')


def main() -> int:
    try:
        run()
        return 0
    except (AssertionError, RuntimeError, OSError, ValueError,
            subprocess.TimeoutExpired) as error:
        print(f'FAIL: {error}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
