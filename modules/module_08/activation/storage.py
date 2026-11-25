"""Local, atomic, no-overwrite storage for public installation artifacts."""

from __future__ import annotations

import os
import stat
import tempfile
from pathlib import Path

MAX_LOCAL_BYTES = 8192


class StorageConflictError(ValueError):
    """The requested path already contains a different or unsafe document."""


def _read_file(path: Path) -> bytes:
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_CLOEXEC", 0)
    fd = os.open(path, flags)
    try:
        file_info = os.fstat(fd)
        if not stat.S_ISREG(file_info.st_mode) or file_info.st_nlink != 1:
            raise StorageConflictError("not a private regular file")
        if file_info.st_mode & 0o077:
            raise StorageConflictError("storage permissions must exclude group and others")
        if file_info.st_uid != os.getuid():
            raise StorageConflictError("file owner mismatch")
        if file_info.st_size > MAX_LOCAL_BYTES:
            raise StorageConflictError("oversize local artifact")
        data = os.read(fd, MAX_LOCAL_BYTES + 1)
        if len(data) > MAX_LOCAL_BYTES:
            raise StorageConflictError("oversize local artifact")
        return data
    finally:
        os.close(fd)


def read_artifact(path: Path) -> bytes:
    """Read only owner-accessible regular files, never following leaf symlinks."""
    return _read_file(Path(path))


def store_once(path: Path, content: bytes) -> bytes:
    """Atomically create an artifact or accept precisely equal existing bytes.

    The parent directory must already exist and be trusted by the caller.
    """
    target = Path(path)
    if type(content) is not bytes or not 0 < len(content) <= MAX_LOCAL_BYTES:
        raise ValueError("invalid artifact size")
    try:
        existing = _read_file(target)
    except FileNotFoundError:
        existing = None
    if existing is not None:
        if existing != content:
            raise StorageConflictError("artifact already exists with different content")
        return existing

    fd, temp_name = tempfile.mkstemp(prefix=".sg08-", dir=target.parent)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        try:
            os.link(temp_name, target, follow_symlinks=False)
        except FileExistsError:
            if _read_file(target) != content:
                raise StorageConflictError("concurrent storage conflict") from None
        else:
            dirfd = os.open(target.parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
            try:
                os.fsync(dirfd)
            finally:
                os.close(dirfd)
        return content
    finally:
        os.unlink(temp_name)
