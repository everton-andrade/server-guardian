"""Host-side opt-in enrollment and controller execution for a disposable Vagrant lab."""
from __future__ import annotations

import argparse
import json
import os
import shlex
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MODULE = ROOT / 'sg-module00-controller-agent-v0.1'
PUBLIC = MODULE / 'bootstrap'
STATE = Path.home() / '.local/state/sg00-controller-lab-v03'
ENV = ROOT / '.controller-venv'
AGENT_ENV = '/home/vagrant/.sg00-venv/bin/python'
AGENT_STATE = '/home/vagrant/.local/state/server-guardian-agent'


class SetupError(Exception):
    """Sanitized setup failure."""


def command(args: list[str], *, capture: bool = False) -> str:
    try:
        result = subprocess.run(
            args, cwd=ROOT, check=True, capture_output=capture,
            text=True, timeout=180,
        )
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        raise SetupError(f'Command failed: {args[0]}') from exc
    return result.stdout.strip() if capture else ''


def vagrant_shell(command_text: str) -> str:
    return command(['vagrant', 'ssh', '-c', command_text], capture=True)


def host_python() -> Path:
    python = ENV / 'bin/python'
    if not python.is_file():
        command([sys.executable, '-m', 'venv', str(ENV)])
    command([str(python), '-m', 'pip', 'install', '--disable-pip-version-check',
             '--editable', str(MODULE)])
    return python


def read_doc(path: Path) -> dict[str, str]:
    data = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(data, dict) or set(data) != {'id', 'role', 'public_key'}:
        raise SetupError('Invalid public identity')
    return data


def initialize_controller(python: Path) -> None:
    identity = STATE / 'identity.json'
    private = STATE / 'private.key'
    if identity.exists() != private.exists():
        raise SetupError('Partial controller state; manual recovery required')
    if not identity.exists():
        command([str(python), '-m', 'sg00.provision', 'controller-init',
                 '--state', str(STATE)])
    PUBLIC.mkdir(parents=True, exist_ok=True)
    dest = PUBLIC / 'controller-public.json'
    contents = identity.read_bytes()
    if dest.exists() and dest.read_bytes() != contents:
        raise SetupError('Controller public identity mismatch')
    dest.write_bytes(contents)
    dest.chmod(0o644)


def ensure_agent() -> None:
    try:
        vagrant_shell(f'test -x {AGENT_ENV}')
    except SetupError:
        command(['vagrant', 'provision', '--provision-with', 'agent'])
        vagrant_shell(f'test -x {AGENT_ENV}')


def enroll_agent() -> None:
    command(['vagrant', 'rsync'])
    remote_controller = (
        '/vagrant/sg-module00-controller-agent-v0.1/'
        'bootstrap/controller-public.json'
    )
    check_cmd = f'test -f {AGENT_STATE}/identity.json'
    try:
        vagrant_shell(check_cmd)
        existing_controller = vagrant_shell(f'cat {AGENT_STATE}/controller.json')
        if json.loads(existing_controller) != read_doc(PUBLIC / 'controller-public.json'):
            raise SetupError('Agent enrolled to another controller; refusing replacement')
    except SetupError as error:
        if 'another controller' in str(error):
            raise
        # Fail closed on partial enrollment: never overwrite an existing key.
        partial = vagrant_shell(
            f'if test -e {AGENT_STATE}/private.key || '
            f'test -e {AGENT_STATE}/controller.json; then echo PARTIAL; fi'
        )
        if partial:
            raise SetupError('Partial Agent identity; manual recovery required')
        vagrant_shell(
            f'{AGENT_ENV} -m sg00.provision agent-init '
            f'--state {AGENT_STATE} --controller-public {remote_controller}'
        )
    doc = json.loads(vagrant_shell(f'cat {AGENT_STATE}/identity.json'))
    agent_public = PUBLIC / 'agent-public.json'
    if agent_public.exists() and json.loads(agent_public.read_text()) != doc:
        raise SetupError('Agent identity changed; refusing trust replacement')
    agent_public.write_text(json.dumps(doc, sort_keys=True) + '\n', encoding='utf-8')
    agent_public.chmod(0o644)


def ssh_details(config: Path) -> tuple[str, int]:
    data = command(['ssh', '-G', '-F', str(config), 'default'], capture=True)
    pairs = {}
    for line in data.splitlines():
        key, _, value = line.partition(' ')
        if key in {'hostname', 'port'}:
            pairs[key] = value.strip()
    if 'hostname' not in pairs or 'port' not in pairs:
        raise SetupError('Cannot identify SSH target')
    return pairs['hostname'], int(pairs['port'])


def pin_host_key() -> None:
    config = PUBLIC / 'ssh_config'
    config.write_text(command(['vagrant', 'ssh-config'], capture=True) + '\n')
    config.chmod(0o600)
    host, port = ssh_details(config)
    # Read host public key via Vagrant's established bootstrap SSH channel.
    key = vagrant_shell('cat /etc/ssh/ssh_host_ed25519_key.pub').strip()
    bits = key.split()
    if len(bits) < 2 or bits[0] != 'ssh-ed25519':
        raise SetupError('Invalid ED25519 host key; refusing enrollment')
    marker = host if port == 22 else f'[{host}]:{port}'
    known = PUBLIC / 'known_hosts'
    new = f'{marker} {bits[0]} {bits[1]}\n'
    if known.exists() and known.read_text() != new:
        raise SetupError('SSH host key changed; refusing automatic replacement')
    known.write_text(new)
    known.chmod(0o600)


def bootstrap() -> None:
    ensure_agent()
    python = host_python()
    initialize_controller(python)
    enroll_agent()
    pin_host_key()
    print('PASS: Controller and Agent enrolled; SSH host key pinned.')


def audit() -> None:
    python = ENV / 'bin/python'
    files = [python, STATE / 'private.key', PUBLIC / 'ssh_config',
             PUBLIC / 'known_hosts', PUBLIC / 'agent-public.json']
    if not all(path.is_file() for path in files):
        raise SetupError('Run ./lab.sh up (or ./lab.sh bootstrap) first')
    command([str(python), '-m', 'sg00.controller', '--state', str(STATE),
             '--ssh-config', str(PUBLIC / 'ssh_config'),
             '--known-hosts', str(PUBLIC / 'known_hosts'),
             '--agent-public', str(PUBLIC / 'agent-public.json')])


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=('bootstrap', 'audit'))
    args = parser.parse_args()
    try:
        if args.action == 'bootstrap':
            bootstrap()
        else:
            audit()
        return 0
    except (SetupError, OSError, ValueError, json.JSONDecodeError) as error:
        print(f'ERROR: {error}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
