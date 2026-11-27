"""P2 root-only lab broker acceptance via existing Vagrant management SSH."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
from uuid import UUID

BASE = Path(__file__).resolve().parents[1]
BROKER = '/opt/server-guardian/p2-broker/p2_privileged_broker.py'
ROOT_COMMAND = f'sudo /usr/bin/python3 {BROKER}'


def vagrant(command: str, timeout: int = 90) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ['vagrant', 'ssh', '-c', command], cwd=BASE, capture_output=True,
        text=True, check=False, timeout=timeout,
    )


def remote(action: str) -> dict[str, object]:
    result = vagrant(f'{ROOT_COMMAND} {action}')
    if result.returncode != 0:
        raise RuntimeError(f'Broker command failed ({result.returncode}): {action}; '
                           f'{result.stderr[-500:]}')
    return json.loads(result.stdout.strip())


def check(ok: bool, message: str) -> None:
    if not ok:
        raise RuntimeError(f'FAIL: {message}')
    print(f'PASS: {message}')


def main() -> int:
    try:
        sync = subprocess.run(['vagrant', 'rsync'], cwd=BASE, capture_output=True,
                              check=False, timeout=180)
        check(sync.returncode == 0, 'Vagrant sync')
        install = vagrant('sudo /bin/bash /vagrant/provisioning/07-p2-broker.sh', 180)
        check(install.returncode == 0,
              f'root-owned broker installation ({install.stderr[-300:]})')
        # Existing transactions are never silently overwritten.
        outstanding = remote('unresolved')['unresolved']
        check(outstanding == [], 'no preexisting unresolved broker transactions')
        baseline = remote('initialize')['fixture_sha256']
        prepared = remote('prepare --payload lab_alpha')
        first_id = str(UUID(str(prepared['txid'])))
        check(prepared['status'] == 'prepared', 'durable backup prepared')
        check(remote('initialize')['fixture_sha256'] == baseline,
              'prepare did not alter fixture')
        interrupted = remote(f'apply --txid {first_id} --payload lab_alpha --interrupt')
        check(interrupted['status'] == 'applying', 'simulated interrupted root operation')
        recovery = remote('recover')
        check({'id': first_id, 'status': 'rolled_back'} in recovery['recovery'],
              'root broker recovered rollback in separate process')
        check(remote('initialize')['fixture_sha256'] == baseline,
              'rollback restored original bytes')
        second = remote('prepare --payload lab_beta')
        second_id = str(UUID(str(second['txid'])))
        check(remote(f'apply --txid {second_id} --payload lab_beta')['status'] == 'success',
              'broker commit verified')
        check(remote('unresolved')['unresolved'] == [], 'no unresolved broker transactions')
        check(vagrant(f'sudo runuser -u sgagent -- /usr/bin/python3 {BROKER} unresolved').returncode != 0,
              'sgagent cannot invoke privileged broker')
        check(vagrant(f'{ROOT_COMMAND} prepare --payload /etc/shadow').returncode != 0,
              'arbitrary payload rejected')
        check(vagrant(f'{ROOT_COMMAND} apply --txid bad --payload lab_alpha').returncode != 0,
              'invalid transaction identifier rejected')
        check(vagrant(f'{ROOT_COMMAND} /etc/ssh/sshd_config').returncode != 0,
              'arbitrary system path rejected')
        check(vagrant('sudo -n -l -U sgagent | grep -q "not allowed to run sudo"').returncode == 0,
              'sgagent has no sudo grants')
        print('PASS: P2 root-only broker laboratory acceptance; system settings untouched')
    except (RuntimeError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired) as exc:
        print(f'ERROR: {exc}', file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
