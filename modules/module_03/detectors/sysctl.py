"""Bounded sysctl reads, without subprocesses or writes."""
from __future__ import annotations

import os
import re
import stat
from pathlib import Path

_KEY = re.compile(r"^[a-z][a-z0-9_]*(?:\.[a-z0-9_]+)+$")
_MAX_VALUE = 128


def read_value(key: str, root: Path = Path("/proc/sys")) -> dict[str, str | None]:
    """Read a single whitelisted sysctl path; reject links and non-files."""
    if not _KEY.fullmatch(key):
        raise ValueError("Invalid sysctl key")
    parts = key.split(".")
    fd: int | None = None
    try:
        fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        for part in parts[:-1]:
            child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = child
        target = os.open(parts[-1], os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW, dir_fd=fd)
        try:
            if not stat.S_ISREG(os.fstat(target).st_mode):
                return {"status": "error", "value": None}
            raw = os.read(target, _MAX_VALUE + 1)
            if len(raw) > _MAX_VALUE:
                return {"status": "error", "value": None}
            value = raw.decode("ascii").strip()
            if not value or any(ord(char) < 32 for char in value):
                return {"status": "error", "value": None}
            return {"status": "collected", "value": value}
        finally:
            os.close(target)
    except FileNotFoundError:
        return {"status": "unavailable", "value": None}
    except PermissionError:
        return {"status": "permission_denied", "value": None}
    except (OSError, UnicodeError):
        return {"status": "error", "value": None}
    finally:
        if fd is not None:
            os.close(fd)
