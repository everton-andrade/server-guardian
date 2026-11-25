"""SG03_SYSCTL_READ_V1: two immutable procfs targets, no subprocess or writes."""
from __future__ import annotations

import os
from pathlib import Path
import stat
import time
from typing import Callable

PARAMETERS = frozenset({'fs.protected_hardlinks', 'fs.protected_symlinks'})
BASE = Path('/proc/sys/fs')
MAX_VALUE_BYTES = 16
MAX_SECONDS = 2.0


class SysctlReadDenied(ValueError):
    """Fixed sysctl read cannot be trusted or completed."""


def _value(raw: bytes) -> int:
    if len(raw) > MAX_VALUE_BYTES or not raw:
        raise SysctlReadDenied('Invalid sysctl size')
    if raw not in (b'0\n', b'1\n', b'0', b'1'):
        raise SysctlReadDenied('Unexpected sysctl value')
    return int(raw.strip())


def read_parameter(
    parameter: str, *, base: Path = BASE,
    clock: Callable[[], float] = time.monotonic,
) -> dict[str, object]:
    """Read procfs using fixed names and O_NOFOLLOW; never accept a path."""
    if type(parameter) is not str or parameter not in PARAMETERS:
        raise SysctlReadDenied('Parameter not allowlisted')
    if base != BASE:
        raise SysctlReadDenied('Unexpected procfs root')
    start = clock()
    dirname = os.open(BASE, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        name = parameter.removeprefix('fs.')
        fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                     dir_fd=dirname)
        try:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_uid != 0:
                raise SysctlReadDenied('Unexpected procfs object')
            raw = os.read(fd, MAX_VALUE_BYTES + 1)
        finally:
            os.close(fd)
    except (OSError, ValueError) as exc:
        raise SysctlReadDenied('Unsafe sysctl read') from exc
    finally:
        os.close(dirname)
    if clock() - start > MAX_SECONDS:
        raise SysctlReadDenied('Sysctl read deadline exceeded')
    return {'schema': 'sg00.sysctl-read-value.v1', 'parameter': parameter,
            'value': _value(raw), 'changed': False, 'source': 'procfs'}
