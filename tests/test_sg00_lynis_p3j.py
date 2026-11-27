"""Regression tests for Lynis-generated 0640 evidence and unsafe paths."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import stat
from uuid import uuid4

from sg00_lynis_backend import ExitState, audit


def _run(tmp_path: Path, *, symlink: bool = False) -> tuple[dict[str, object], Path]:
    execution_id = str(uuid4())

    def runner(argv: list[str], timeout: int) -> ExitState:
        logfile = Path(argv[argv.index('--logfile') + 1])
        report = Path(argv[argv.index('--report-file') + 1])
        logfile.write_bytes(b'original Lynis log\n')
        report.write_bytes(b'hardening_index=58\n')
        os.chmod(logfile, 0o640)
        os.chmod(report, 0o640)
        if symlink:
            logfile.unlink()
            logfile.symlink_to(report)
        return ExitState(0, False, None)

    result = audit(execution_id, root=tmp_path, runner=runner,
                   check_root=False)
    return result, tmp_path / execution_id


def test_group_readable_artifacts_are_normalized_without_data_changes(tmp_path: Path) -> None:
    result, directory = _run(tmp_path)
    assert result['status'] == 'collected'
    assert result['hardening_index'] == 58
    for filename, expected in (
        ('lynis.log', b'original Lynis log\n'),
        ('lynis-report.dat', b'hardening_index=58\n'),
    ):
        path = directory / filename
        assert path.read_bytes() == expected
        assert stat.S_IMODE(path.stat().st_mode) == 0o600
        assert result['artifacts'][filename] == {
            'sha256': hashlib.sha256(expected).hexdigest(),
            'size': len(expected),
        }


def test_symlink_output_is_rejected_without_mutating_target(tmp_path: Path) -> None:
    result, directory = _run(tmp_path, symlink=True)
    assert result['status'] == 'failed'
    assert result['error'] in ('OSError', 'LynisBackendError')
    report = directory / 'lynis-report.dat'
    assert stat.S_IMODE(report.stat().st_mode) == 0o640
    assert report.read_bytes() == b'hardening_index=58\n'


def test_nonzero_audit_does_not_claim_evidence(tmp_path: Path) -> None:
    result = audit(str(uuid4()), root=tmp_path, check_root=False,
                   runner=lambda args, timeout: ExitState(2, False, 'audit_failed'))
    assert result['status'] == 'failed'
    assert result['artifacts'] == {}
