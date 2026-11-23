"""Restricted Lynis broker backend; not a CLI or an authorization endpoint.

Only the already authenticated, privileged M00 broker may invoke this code.
No package installations or system configuration changes are performed here.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import os
from pathlib import Path
import re
import stat
import subprocess
from typing import Callable
from uuid import UUID

ROOT = Path('/var/lib/server-guardian/lynis-evidence')
LYNIS = '/usr/sbin/lynis'
MAX_ARTIFACT = 32 * 1024 * 1024
INDEX = re.compile(rb'(?m)^hardening_index=(\d{1,3})\s*$')


class LynisBackendError(RuntimeError):
    """Refuse partial, untrustworthy or unsafe broker results."""


@dataclass(frozen=True)
class ExitState:
    code: int | None
    timed_out: bool
    error: str | None


Runner = Callable[[list[str], int], ExitState]


def bounded_run(argv: list[str], timeout: int) -> ExitState:
    """Run only an internally constructed argv; never use a shell."""
    try:
        result = subprocess.run(
            argv, check=False, shell=False, stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            timeout=timeout, env={'PATH': '/usr/sbin:/usr/bin:/sbin:/bin',
                                  'LANG': 'C', 'LC_ALL': 'C'},
        )
    except subprocess.TimeoutExpired:
        return ExitState(None, True, 'timeout')
    except OSError as exc:
        return ExitState(None, False, type(exc).__name__)
    return ExitState(result.returncode, False, None)


def _canonical_uuid(value: str) -> str:
    if type(value) is not str:
        raise LynisBackendError('Invalid execution identifier')
    try:
        if str(UUID(value)) != value:
            raise ValueError('Noncanonical UUID')
    except ValueError as exc:
        raise LynisBackendError('Invalid execution identifier') from exc
    return value


def _require_root_dir(root: Path, *, check_root: bool) -> None:
    if check_root and os.geteuid() != 0:
        raise LynisBackendError('Root required')
    try:
        info = root.lstat()
    except OSError as exc:
        raise LynisBackendError('Evidence root unavailable') from exc
    if not stat.S_ISDIR(info.st_mode) or (info.st_mode & 0o077):
        raise LynisBackendError('Unsafe evidence root')
    if check_root and info.st_uid != 0:
        raise LynisBackendError('Evidence root is not root-owned')


def _secure_lynis_output(path: Path) -> None:
    """Restrict newly generated Lynis output without changing its bytes.

    A Lynis invocation may create files as 0640 despite the process umask.
    Only regular, single-link files owned by this privileged executor are
    accepted; symlinks and hardlinks cannot be normalized into evidence.
    """
    flags = os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_NONBLOCK', 0)
    fd = os.open(path, flags)
    try:
        info = os.fstat(fd)
        if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
                or info.st_uid != os.geteuid()):
            raise LynisBackendError('Unsafe Lynis output ownership or type')
        os.fchmod(fd, 0o600)
        os.fsync(fd)
    finally:
        os.close(fd)


def _read_verified(path: Path) -> tuple[str, int, bytes]:
    flags = os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_NONBLOCK', 0)
    fd = os.open(path, flags)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_size <= 0:
            raise LynisBackendError('Invalid evidence artifact')
        if info.st_size > MAX_ARTIFACT or (info.st_mode & 0o077):
            raise LynisBackendError('Unsafe evidence artifact')
        payload = bytearray()
        while len(payload) <= MAX_ARTIFACT:
            block = os.read(fd, min(65536, MAX_ARTIFACT + 1 - len(payload)))
            if not block:
                break
            payload.extend(block)
        if len(payload) > MAX_ARTIFACT or len(payload) != info.st_size:
            raise LynisBackendError('Evidence size changed or exceeded limit')
        return hashlib.sha256(payload).hexdigest(), len(payload), bytes(payload)
    finally:
        os.close(fd)


def audit(
    execution_id: str,
    *,
    root: Path = ROOT,
    runner: Runner = bounded_run,
    check_root: bool = True,
    timeout: int = 900,
) -> dict[str, object]:
    """Create isolated evidence files; caller MUST authorize before invoking.

    The output is local metadata only: NOT an authenticated receipt and NOT a
    substitute for the signed artifact transport of the M00 Controller.
    """
    _canonical_uuid(execution_id)
    if not 30 <= timeout <= 900:
        raise LynisBackendError('Invalid timeout')
    if check_root and root != ROOT:
        raise LynisBackendError('Nonstandard evidence location denied')
    _require_root_dir(root, check_root=check_root)
    run_dir = root / execution_id
    run_dir.mkdir(mode=0o700)  # fail if already used: no overwrite
    if run_dir.is_symlink():
        raise LynisBackendError('Unsafe run directory')
    logfile = run_dir / 'lynis.log'
    report = run_dir / 'lynis-report.dat'
    command = [LYNIS, 'audit', 'system', '--quick', '--no-colors',
               '--logfile', str(logfile), '--report-file', str(report)]
    previous_umask = os.umask(0o077)
    try:
        state = runner(command, timeout)
    finally:
        os.umask(previous_umask)
    output: dict[str, object] = {
        'schema': 'sg00.lynis-local-audit.v1', 'execution_id': execution_id,
        'status': 'failed', 'returncode': state.code,
        'timed_out': state.timed_out, 'error': state.error,
        'artifacts': {}, 'hardening_index': None,
        'signature_verified': False,
    }
    if state.code != 0 or state.error or state.timed_out:
        return output
    try:
        _secure_lynis_output(logfile)
        _secure_lynis_output(report)
        log_hash, log_size, _ = _read_verified(logfile)
        rep_hash, rep_size, data = _read_verified(report)
        match = INDEX.search(data)
        if match is None or not 0 <= int(match.group(1)) <= 100:
            raise LynisBackendError('Missing or invalid hardening index')
        index = int(match.group(1))
    except (OSError, LynisBackendError) as exc:
        output['error'] = type(exc).__name__
        return output
    output.update({
        'status': 'collected', 'hardening_index': index,
        'artifacts': {
            'lynis.log': {'sha256': log_hash, 'size': log_size},
            'lynis-report.dat': {'sha256': rep_hash, 'size': rep_size},
        },
    })
    return output
