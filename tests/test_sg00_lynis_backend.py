"""Unit tests only: no root, apt, SSH or real audit is performed."""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path
import uuid

import pytest

from tools.sg00_lynis_backend import (
    ExitState, LynisBackendError, audit,
)
from tools.sg00_lynis_install_policy import (
    InstallGate, InstallationDenied, authorize_install,
)

EXECUTION_ID = str(uuid.UUID('c92c53e6-c086-4e4f-9d85-99a6482965d3'))


def _ready() -> InstallGate:
    return InstallGate('lynis', 'package.install.lynis', True, True,
                       True, True, True)


def test_fixed_install_command() -> None:
    assert authorize_install(_ready())[-2:] == ('--', 'lynis')


@pytest.mark.parametrize('field', [
    'consent', 'signed_authorization_verified', 'replay_claimed',
    'official_repository_verified', 'package_available',
])
def test_install_gate_rejects_missing(field: str) -> None:
    with pytest.raises(InstallationDenied):
        authorize_install(replace(_ready(), **{field: False}))


def test_install_gate_rejects_wrong_package() -> None:
    with pytest.raises(InstallationDenied):
        authorize_install(replace(_ready(), package='bash'))


def test_install_gate_rejects_non_boolean() -> None:
    with pytest.raises(InstallationDenied):
        authorize_install(replace(_ready(), consent=1))


def test_audit_collects_hashes(tmp_path: Path) -> None:
    tmp_path.chmod(0o700)

    def fake_runner(argv: list[str], timeout: int) -> ExitState:
        assert argv[:3] == ['/usr/sbin/lynis', 'audit', 'system']
        log = Path(argv[argv.index('--logfile') + 1])
        log.write_bytes(b'log\n')
        log.chmod(0o600)
        report = Path(argv[argv.index('--report-file') + 1])
        report.write_bytes(b'hardening_index=57\n')
        report.chmod(0o600)
        return ExitState(0, False, None)

    result = audit(EXECUTION_ID, root=tmp_path, runner=fake_runner,
                   check_root=False)
    assert result['status'] == 'collected'
    assert result['hardening_index'] == 57
    assert len(result['artifacts']['lynis.log']['sha256']) == 64
    assert result['signature_verified'] is False


def test_audit_rejects_reused_id(tmp_path: Path) -> None:
    tmp_path.chmod(0o700)
    runner = lambda argv, timeout: ExitState(1, False, None)
    audit(EXECUTION_ID, root=tmp_path, runner=runner, check_root=False)
    with pytest.raises(FileExistsError):
        audit(EXECUTION_ID, root=tmp_path, runner=runner, check_root=False)


def test_audit_timeout_is_not_success(tmp_path: Path) -> None:
    tmp_path.chmod(0o700)
    result = audit(EXECUTION_ID, root=tmp_path,
                   runner=lambda a, t: ExitState(None, True, 'timeout'),
                   check_root=False)
    assert result['status'] == 'failed'
    assert result['hardening_index'] is None


def test_audit_without_report_is_not_success(tmp_path: Path) -> None:
    tmp_path.chmod(0o700)
    result = audit(EXECUTION_ID, root=tmp_path,
                   runner=lambda a, t: ExitState(0, False, None),
                   check_root=False)
    assert result['status'] == 'failed'


def test_noncanonical_id_denied(tmp_path: Path) -> None:
    tmp_path.chmod(0o700)
    with pytest.raises(LynisBackendError):
        audit(EXECUTION_ID.upper(), root=tmp_path, check_root=False)


def test_unsafe_root_denied(tmp_path: Path) -> None:
    tmp_path.chmod(0o755)
    with pytest.raises(LynisBackendError):
        audit(EXECUTION_ID, root=tmp_path, check_root=False)
