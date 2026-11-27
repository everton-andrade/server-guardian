"""Bounded, read-only /etc file inventory. No symlink traversal."""

from __future__ import annotations

import hashlib
import os
import stat
from pathlib import Path
from typing import Any

from .contracts import SCHEMA_VERSION, utc_now

CHUNK_SIZE = 1024 * 1024


def _hash_regular_file(path: Path, expected: os.stat_result, max_file_bytes: int) -> tuple[str | None, str]:
    """Hash only the originally observed regular inode, rejecting replacements."""
    if expected.st_size > max_file_bytes:
        return None, "oversized"
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
    try:
        opened = os.fstat(fd)
        if not stat.S_ISREG(opened.st_mode) or (opened.st_dev, opened.st_ino) != (expected.st_dev, expected.st_ino):
            return None, "changed_during_scan"
        digest = hashlib.sha256()
        total = 0
        with os.fdopen(os.dup(fd), "rb") as stream:
            while True:
                chunk = stream.read(CHUNK_SIZE)
                if not chunk:
                    break
                total += len(chunk)
                if total > max_file_bytes:
                    return None, "oversized"
                digest.update(chunk)
        after = os.fstat(fd)
        if (opened.st_size, opened.st_mtime_ns, opened.st_ctime_ns) != (after.st_size, after.st_mtime_ns, after.st_ctime_ns):
            return None, "changed_during_scan"
        return digest.hexdigest(), "collected"
    finally:
        os.close(fd)


def collect_manifest(root: Path = Path("/etc"), max_files: int = 50000,
                     max_file_bytes: int = 16 * 1024 * 1024) -> dict[str, Any]:
    """Record metadata and hashes for files under root, without reading symlink targets."""
    if max_files < 1 or max_file_bytes < 1:
        raise ValueError("Limits must be positive")
    if not root.is_dir():
        raise ValueError("Snapshot root must be a directory")
    root = root.resolve(strict=True)
    records: dict[str, dict[str, Any]] = {}
    problems: list[dict[str, str]] = []
    truncated = False

    def on_error(error: OSError) -> None:
        problems.append({"path": str(error.filename or root), "error": type(error).__name__})

    for base, dirs, files in os.walk(root, followlinks=False, onerror=on_error):
        dirs[:] = sorted(dirs)
        for name in sorted(dirs + files):
            if len(records) >= max_files:
                truncated = True
                break
            path = Path(base) / name
            relative = path.relative_to(root).as_posix()
            try:
                info = path.lstat()
                kind = ("symlink" if stat.S_ISLNK(info.st_mode) else
                        "file" if stat.S_ISREG(info.st_mode) else
                        "directory" if stat.S_ISDIR(info.st_mode) else "other")
                record: dict[str, Any] = {"kind": kind, "mode": stat.S_IMODE(info.st_mode),
                                          "uid": info.st_uid, "gid": info.st_gid,
                                          "size": info.st_size, "sha256": None, "status": "collected"}
                if kind == "file":
                    try:
                        record["sha256"], record["status"] = _hash_regular_file(path, info, max_file_bytes)
                    except PermissionError:
                        record["status"] = "permission_denied"
                    except OSError:
                        record["status"] = "error"
                records[relative] = record
            except OSError as error:
                records[relative] = {"status": "error", "error": type(error).__name__}
        if truncated:
            break
    return {"schema_version": SCHEMA_VERSION, "collected_at": utc_now(),
            "root": str(root), "records": records, "problems": problems,
            "complete": not truncated and not problems and all(
                item.get("status") == "collected" for item in records.values()),
            "truncated": truncated}
