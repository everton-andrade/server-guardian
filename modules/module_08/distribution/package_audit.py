"""Read-only pre-release audit of a staged customer distribution tree.

Conservative deny-by-default checks. This does NOT certify a package as safe;
manual dependency/license and provenance review is still necessary.
"""

from __future__ import annotations

import os
import re
import stat
from dataclasses import dataclass
from pathlib import Path

MAX_FILES = 20_000
MAX_FILE_BYTES = 25 * 1024 * 1024
MAX_TOTAL_BYTES = 256 * 1024 * 1024

_BLOCKED_PARTS = frozenset({
    ".git", ".venv", ".controller-venv", ".vagrant", "__pycache__",
    ".pytest_cache", "node_modules", "private", "secrets", "issuer",
    "server-guardian-license-issuer", "customer-data", "activation-state",
})
_BLOCKED_SUFFIXES = frozenset({".pem", ".key", ".p12", ".pfx", ".sqlite", ".db"})
_KEY_MARKER = re.compile(rb"-----BEGIN (?:ENCRYPTED |RSA |EC |OPENSSH )?PRIVATE KEY-----")


@dataclass(frozen=True)
class AuditResult:
    """Structured finding; passing only means this limited audit found no issue."""

    passed: bool
    files_checked: int
    issues: tuple[str, ...]


def _suspicious(path: Path) -> bool:
    pieces = {component.lower() for component in path.parts}
    return bool(pieces & _BLOCKED_PARTS) or path.suffix.lower() in _BLOCKED_SUFFIXES


def audit_distribution(root: Path) -> AuditResult:
    """Reject prohibited paths, links, special files and embedded key markers.

    Uses lstat/open(O_NOFOLLOW) and file-descriptor stat to avoid following
    symlinks. Stage must not be writable by an untrusted concurrent process.
    """
    if not isinstance(root, Path) or root.is_symlink() or not root.is_dir():
        return AuditResult(False, 0, ("invalid staging root",))
    issues: list[str] = []
    count = 0
    total = 0
    for base, dirs, names in os.walk(root, followlinks=False):
        base_path = Path(base)
        for name in dirs[:]:
            target = base_path / name
            relative = target.relative_to(root)
            if _suspicious(relative) or target.is_symlink():
                issues.append(f"blocked directory: {relative}")
                dirs.remove(name)
        for name in names:
            item = base_path / name
            relative = item.relative_to(root)
            count += 1
            if count > MAX_FILES:
                return AuditResult(False, count, tuple(issues + ["too many files"]))
            if _suspicious(relative):
                issues.append(f"blocked file: {relative}")
                continue
            info = item.lstat()
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                issues.append(f"unsafe file: {relative}")
                continue
            total += info.st_size
            if info.st_size > MAX_FILE_BYTES or total > MAX_TOTAL_BYTES:
                issues.append(f"size limit: {relative}")
                continue
            try:
                fd = os.open(item, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
                try:
                    opened = os.fstat(fd)
                    if not stat.S_ISREG(opened.st_mode) or opened.st_nlink != 1:
                        issues.append(f"unsafe opened file: {relative}")
                        continue
                    # For small packages, a bounded scan is acceptable.
                    content = os.read(fd, MAX_FILE_BYTES + 1)
                    if len(content) > MAX_FILE_BYTES or _KEY_MARKER.search(content):
                        issues.append(f"private key marker or oversized: {relative}")
                finally:
                    os.close(fd)
            except OSError:
                issues.append(f"unreadable or changed file: {relative}")
    return AuditResult(not issues, count, tuple(issues))
