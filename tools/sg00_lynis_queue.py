"""Authenticated broker-to-worker handoff for the fixed Lynis install operation.

Only call enqueue_install() AFTER signed M00 authorization has spent its nonce.
The worker verifies the root broker's domain-separated signed intent.
"""
from __future__ import annotations

from pathlib import Path
import json
import os
import stat
import time
from typing import Any
from uuid import UUID

from sg00_lynis_broker_receipts import issue
from p2_signed_policy import canonical

QUEUE = Path('/var/lib/server-guardian/lynis-installer')
INTENT = 'sg00.lynis-executor-intent.v1'
ALLOWED = frozenset({'package.install.lynis', 'audit.lynis.run'})


class QueueFailure(RuntimeError):
    """Explicitly incomplete execution: do not claim installation."""


def identifier(value: Any) -> str:
    if not isinstance(value, str) or type(value) is not str:
        raise QueueFailure('Invalid identifier')
    try:
        if str(UUID(value)) != value:
            raise ValueError('noncanonical')
    except ValueError as exc:
        raise QueueFailure('Invalid identifier') from exc
    return value


def guarded_dir(path: Path) -> None:
    info = path.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o077:
        raise QueueFailure('Unsafe queue directory')


def write_new(path: Path, payload: bytes) -> None:
    if len(payload) > 16_384:
        raise QueueFailure('Oversize queue message')
    flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, 'O_NOFOLLOW', 0)
    temporary = path.with_suffix('.tmp')
    fd = os.open(temporary, flags, 0o600)
    try:
        with os.fdopen(fd, 'wb') as output:
            output.write(payload)
            output.flush()
            os.fsync(output.fileno())
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise
    try:
        os.link(temporary, path, follow_symlinks=False)
    finally:
        temporary.unlink(missing_ok=True)
    dir_fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(dir_fd)
    finally:
        os.close(dir_fd)


def enqueue_operation(request: dict[str, Any], *, root: Path, queue: Path = QUEUE,
                      deadline: float = 925.0, poll: float = 0.25) -> dict[str, Any]:
    """Queue fixed action, wait for signed-intent worker, never run APT here."""
    if os.geteuid() != 0 or request.get('operation') not in ALLOWED:
        raise QueueFailure('Forbidden executor action')
    if request.get('approved_install') is not (request['operation'] == 'package.install.lynis'):
        raise QueueFailure('Inconsistent installation consent')
    request_id = identifier(request.get('request_id'))
    for name in ('jobs', 'results'):
        guarded_dir(queue / name)
    intent = {'schema': INTENT, 'request_id': request_id,
              'execution_id': identifier(request.get('execution_id')),
              'operation': request['operation'],
              'approved_install': request['approved_install']}
    signed = issue(root, request, intent)
    body = canonical({'request': request, 'intent': intent, 'receipt': signed})
    write_new(queue / 'jobs' / (request_id + '.json'), body)
    result_path = queue / 'results' / (request_id + '.json')
    end = time.monotonic() + deadline
    while time.monotonic() < end:
        if result_path.exists():
            with result_path.open('rb') as source:
                blob = source.read(16385)
            if len(blob) > 16384:
                raise QueueFailure('Oversize executor result')
            data = json.loads(blob)
            if (not isinstance(data, dict) or data.get('request_id') != request_id
                    or not isinstance(data.get('result'), dict)):
                raise QueueFailure('Invalid executor result')
            return data['result']
        time.sleep(poll)
    raise QueueFailure('Executor timed out; operation state must be reconciled')
