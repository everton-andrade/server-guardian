"""Exercise the rollback script with a temporary snapshot and stubbed commands."""
from pathlib import Path
import os
import shutil
import subprocess

import pytest


@pytest.fixture
def rollback(tmp_path: Path):
    snapshots = tmp_path / 'snapshots'
    snapshot = snapshots / 'run-test'
    snapshot.mkdir(parents=True)
    (snapshot / 'manifest').write_text('present|/etc/netplan/01-netcfg.yaml\n')
    tools = tmp_path / 'bin'
    tools.mkdir()
    log = tmp_path / 'commands'
    stub = tools / 'stub'
    stub.write_text(
        '#!/bin/bash\n'
        'command=${0##*/}\n'
        'printf "%s %s\\n" "$command" "$*" >> "$COMMAND_LOG"\n'
        '[[ "$command $*" != "$FAIL_COMMAND" ]] || exit 1\n'
        'if [[ "$command" == ip ]]; then printf "default via 192.0.2.1\\n"; fi\n'
    )
    stub.chmod(0o755)
    for name in ('cp', 'netplan', 'systemctl', 'ip', 'logger'):
        (tools / name).symlink_to(stub)
    original = Path(__file__).resolve().parents[1] / 'provisioning/rollback.sh'
    script = tmp_path / 'rollback.sh'
    script.write_text(original.read_text().replace(
        '/var/lib/server-guardian-vagrant-v02/snapshots', str(snapshots),
    ))

    def run(failure: str = '', *, automatic: bool = True):
        arguments = [shutil.which('bash'), str(script)]
        if automatic:
            arguments.append('--automatic')
        arguments.append(str(snapshot))
        environment = {
            'PATH': f'{tools}:/usr/bin:/bin',
            'COMMAND_LOG': str(log),
            'FAIL_COMMAND': failure,
        }
        result = subprocess.run(
            arguments, env=environment, capture_output=True, text=True, timeout=10,
        )
        return result, log.read_text() if log.exists() else ''

    return snapshot, run


@pytest.mark.parametrize('failure', [
    'netplan generate',
    'netplan apply',
    'systemctl restart systemd-resolved',
    'systemctl is-active --quiet systemd-resolved',
    'ip -4 route show default',
])
def test_failed_rollback_remains_pending(rollback, failure: str) -> None:
    snapshot, run = rollback
    result, commands = run(failure)
    assert result.returncode != 0
    assert 'Recovery pending' in result.stderr
    assert 'Restored' not in result.stdout
    assert 'logger ' not in commands
    assert (snapshot / 'pending').is_file()
    assert not (snapshot / 'restored').exists()

    retry, _ = run()
    assert retry.returncode == 0, retry.stderr
    assert (snapshot / 'restored').is_file()


def test_late_timer_leaves_committed_snapshot_alone(rollback) -> None:
    snapshot, run = rollback
    (snapshot / 'committed').touch()
    result, commands = run()
    assert result.returncode == 0
    assert commands == ''

    manual, commands = run(automatic=False)
    assert manual.returncode == 0, manual.stderr
    assert 'netplan apply' in commands
    assert (snapshot / 'restored').is_file()
    assert not (snapshot / 'committed').exists()
