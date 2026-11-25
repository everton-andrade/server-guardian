"""Run a fixed P2 fixture acceptance flow in the existing Vagrant VM."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
from uuid import UUID

ROOT = Path(__file__).resolve().parent.parent
AGENT = '/opt/server-guardian/p2-runtime/p2_fixture_engine.py'
PREFIX = f'sudo runuser -u sgagent -- /usr/bin/python3 {AGENT}'


def remote(command: str, *, timeout: int = 75) -> dict[str, object]:
    result = subprocess.run(['vagrant', 'ssh', '-c', f'{PREFIX} {command}'],
                            cwd=ROOT, capture_output=True, timeout=timeout,
                            check=False, text=True)
    if result.returncode:
        raise RuntimeError(f'Remote P2 fixture operation failed: {command}')
    try:
        return json.loads(result.stdout.strip())
    except ValueError as exc:
        raise RuntimeError('Invalid remote JSON') from exc


def require(condition: bool, label: str) -> None:
    if not condition:
        raise RuntimeError(f'P2 check failed: {label}')
    print(f'PASS: {label}')


def main() -> int:
    try:
        p1 = subprocess.run([str(ROOT / '.controller-venv/bin/python'),
                             str(ROOT / 'tools/p1_lab.py'), 'verify'],
                            cwd=ROOT, check=False, capture_output=True, timeout=120)
        require(p1.returncode == 0,
                'P1 dedicated Agent verification (required prerequisite)')
        bootstrap = subprocess.run(['vagrant', 'rsync'], cwd=ROOT,
                                   check=False, capture_output=True, timeout=150)
        require(bootstrap.returncode == 0, 'Vagrant project synchronized')
        install = subprocess.run(['vagrant', 'ssh', '-c',
                                  'sudo /bin/bash /vagrant/provisioning/06-p2-fixture.sh'],
                                 cwd=ROOT, check=False, capture_output=True, timeout=180)
        require(install.returncode == 0, 'P2 fixture runtime installed as root-owned code')
        initial = remote('initialize')
        require(initial['status'] == 'initialized', 'fixture initialized')
        first = remote('prepare --payload demo_a')
        tx = str(UUID(str(first['txid'])))
        require(first['status'] == 'prepared', 'backup prepared remotely')
        interrupted = remote(f'apply --txid {tx} --payload demo_a --interrupt')
        require(interrupted['status'] == 'applying', 'simulated interruption persisted')
        recovered = remote('recover')
        require(recovered['recovery'] == [{'id': tx, 'status': 'rolled_back'}],
                'rollback after independent Agent process')
        require(remote(f'status --txid {tx}')['status'] == 'rolled_back',
                'rollback durable')
        next_tx = str(UUID(str(remote('prepare --payload demo_b')['txid'])))
        applied = remote(f'apply --txid {next_tx} --payload demo_b')
        require(applied['status'] == 'success', 'verified remote commit')
        require(remote('unresolved')['unresolved'] == [], 'no unresolved transactions')
        print('PASS: P2 fixture-only remote transactions; no sudo granted to sgagent')
    except (RuntimeError, KeyError, TypeError, ValueError, subprocess.TimeoutExpired) as exc:
        print(f'ERROR: {exc}', file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
