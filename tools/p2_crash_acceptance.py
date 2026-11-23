"""Host-side P2 process-crash acceptance on the Ubuntu Vagrant fixture only."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
from uuid import UUID

BASE = Path(__file__).resolve().parents[1]
BROKER = '/opt/server-guardian/p2-broker/p2_privileged_broker.py'
WORKER = '/opt/server-guardian/p2-broker/p2_crash_worker.py'
FIXTURE = '/var/lib/server-guardian/p2-broker-lab/fixtures/control.txt'


def vagrant(cmd: str, timeout: int = 100) -> subprocess.CompletedProcess[str]:
    return subprocess.run(['vagrant', 'ssh', '-c', cmd], cwd=BASE,
                          capture_output=True, text=True, timeout=timeout,
                          check=False)


def broker(action: str) -> dict:
    completed = vagrant(f'sudo /usr/bin/python3 {BROKER} {action}')
    if completed.returncode != 0:
        raise RuntimeError(f'Broker failed: {action}: {completed.stderr[-300:]}')
    return json.loads(completed.stdout)


def fixture_hash() -> str:
    completed = vagrant(f'sudo /usr/bin/sha256sum {FIXTURE}')
    pieces = completed.stdout.split()
    if completed.returncode != 0 or len(pieces) != 2 or pieces[1] != FIXTURE:
        raise RuntimeError('Unable to verify fixed fixture')
    return pieces[0]


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)
    print(f'PASS: {message}')


def scenario(point: str) -> None:
    before = fixture_hash()
    tx = broker('prepare --payload lab_alpha')
    txid = str(UUID(tx['txid']))
    require(tx['status'] == 'prepared', f'{point}: durable prepare')
    crash = vagrant(f'sudo /usr/bin/python3 {WORKER} --txid {txid} --point {point}')
    # SSH maps the remote exit status 91; do not assume an SSH transport failure.
    require(crash.returncode == 91, f'{point}: process exited abruptly')
    require(broker(f'status --txid {txid}')['status'] == 'applying',
            f'{point}: journal records interrupted operation')
    outcome = broker('recover')
    require({'id': txid, 'status': 'rolled_back'} in outcome['recovery'],
            f'{point}: rollback committed')
    require(fixture_hash() == before, f'{point}: original fixture SHA-256 restored')
    require(broker('unresolved')['unresolved'] == [],
            f'{point}: no unresolved transactions')


def main() -> int:
    try:
        require(broker('unresolved')['unresolved'] == [],
                'no existing unresolved transactions before testing')
        for point in ('before_replace', 'after_replace'):
            scenario(point)
        print('PASS: P2 broker process crashes recovered; no system hardening')
        return 0
    except (OSError, ValueError, KeyError, TypeError, RuntimeError,
            subprocess.TimeoutExpired) as error:
        print(f'ERROR: crash acceptance: {error}', file=sys.stderr)
        print('INFO: inspect broker unresolved state before retrying', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
