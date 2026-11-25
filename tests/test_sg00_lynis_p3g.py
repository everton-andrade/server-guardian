"""P3G restricted installer contract tests, no apt executed."""
from __future__ import annotations

from unittest.mock import patch
import pytest

from sg00_lynis_apt_install import (
    CommandResult, InstallRejected, _packages, install_lynis, preflight,
)

POLICY = '''lynis:
  Installed: (none)
  Candidate: 3.0.9-1
  Version table:
     3.0.9-1 500
        500 http://archive.ubuntu.com/ubuntu jammy/universe amd64 Packages
            release v=22.04,o=Ubuntu,a=jammy,n=jammy,l=Ubuntu,c=universe,b=amd64
'''


def test_package_allowlist_from_apt_simulation() -> None:
    assert _packages('Inst lynis (3.0.9-1 Ubuntu:22.04/jammy [all])\n') == ('lynis',)


@pytest.mark.parametrize('output', [
    'Remv openssh-server [1]\nInst lynis (1)\n',
    'Upg linux-image [1]\nInst lynis (1)\n',
    'Inst other (1)\n',
    'Inst lynis (1)\nInst lynis (1)\n',
])
def test_simulation_rejects_unexpected_changes(output: str) -> None:
    with pytest.raises(InstallRejected):
        _packages(output)


def test_preflight_official_candidate() -> None:
    def run(argv: tuple[str, ...], _timeout: int) -> CommandResult:
        if argv[0].endswith('lsb_release'):
            return CommandResult(0, 'jammy\n')
        if argv[0].endswith('apt-get'):
            return CommandResult(0, 'Inst lynis (3.0.9-1 Ubuntu:22.04/jammy [all])\n')
        return CommandResult(0, POLICY)
    with patch('sg00_lynis_apt_install.os_release', return_value={'distribution': 'ubuntu', 'version': '22.04'}):
        result = preflight(run)
    assert result['source_metadata_verified'] is True
    assert result['packages'] == ['lynis']


def test_preflight_rejects_other_origin() -> None:
    def run(argv: tuple[str, ...], _timeout: int) -> CommandResult:
        if argv[0].endswith('lsb_release'):
            return CommandResult(0, 'jammy\n')
        if argv[0].endswith('apt-get'):
            return CommandResult(0, 'Inst lynis (3.0.9-1 Ubuntu:22.04/jammy [all])\n')
        return CommandResult(0, POLICY.replace('o=Ubuntu', 'o=Evil'))
    with patch('sg00_lynis_apt_install.os_release', return_value={'distribution': 'ubuntu', 'version': '22.04'}):
        with pytest.raises(InstallRejected):
            preflight(run)


def test_idempotent_install_does_not_call_apt() -> None:
    def forbidden(*_args: object) -> None:
        raise AssertionError('APT not allowed')
    result = install_lynis(
        runner=forbidden,
        inspector=lambda: {'installed': True, 'functional': True,
                           'lynis_version': '3.0.9'},
        plan=forbidden,
    )
    assert result['status'] == 'already_installed'
    assert result['changed'] is False


def test_authorized_install_uses_fixed_apt_argv() -> None:
    calls: list[tuple[str, ...]] = []
    inspections = iter([
        {'installed': False, 'functional': False},
        {'installed': True, 'functional': True, 'lynis_version': '3.0.9'},
    ])
    def run(argv: tuple[str, ...], timeout: int) -> CommandResult:
        calls.append(argv)
        assert timeout == 600
        return CommandResult(0, '')
    result = install_lynis(
        runner=run, inspector=lambda: next(inspections),
        plan=lambda _: {'source_metadata_verified': True, 'packages': ['lynis'], 'versions': {'lynis': '3.0.9-1'}},
    )
    assert result['status'] == 'installed'
    assert calls[0][-3:] == ('install', '--', 'lynis=3.0.9-1')
    assert '--no-remove' in calls[0]
    assert '--no-upgrade' in calls[0]


def test_apt_failure_not_pass() -> None:
    result = install_lynis(
        runner=lambda _argv, _timeout: CommandResult(100, 'failure'),
        inspector=lambda: {'installed': False, 'functional': False},
        plan=lambda _: {'source_metadata_verified': True, 'packages': ['lynis'], 'versions': {'lynis': '3.0.9-1'}},
    )
    assert result['status'] == 'failed'
    assert result['changed'] == 'unknown'


def test_missing_provenance_never_installs() -> None:
    def forbidden(*_args: object) -> None:
        raise AssertionError('APT must not run')
    with pytest.raises(InstallRejected):
        install_lynis(
            runner=forbidden,
            inspector=lambda: {'installed': False, 'functional': False},
            plan=lambda _: {'source_metadata_verified': False},
        )
