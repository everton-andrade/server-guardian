"""Build and verify a restricted SG08 client-only ZIP release.

This is not a full Server Guardian distribution or a security attestation.
Only known source/docs paths in the caller-provided isolated staging tree
are accepted. The staging tree must not be concurrently modified.
"""

from __future__ import annotations

import hashlib
import json
import os
import stat
import zipfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from .package_audit import audit_distribution

_MAX_ARCHIVE = 32 * 1024 * 1024
_MAX_ENTRIES = 512
_PREFIX = "modules/module_08/"
_MANIFEST = "SG08-MANIFEST.json"


@dataclass(frozen=True)
class BundleResult:
    """An archive verification decision, without running any archive content."""

    passed: bool
    issues: tuple[str, ...]
    files_checked: int


def _allowed(name: str) -> bool:
    path = PurePosixPath(name)
    if not name.startswith(_PREFIX) or "\\" in name:
        return False
    if path.is_absolute() or any(p in (".", "..", "") for p in path.parts):
        return False
    tail = path.parts[2:]
    if not tail or len(tail) > 5:
        return False
    if "tests" in tail or "__pycache__" in tail:
        return False
    return path.suffix == ".py" or (
        tail[0] == "docs" and path.suffix == ".md"
    )


def _canonical(obj: object) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True).encode("ascii") + b"\n"


def _entries(root: Path) -> dict[str, bytes]:
    if not root.is_dir() or root.is_symlink():
        raise ValueError("invalid staging root")
    result: dict[str, bytes] = {}
    for current, dirs, names in os.walk(root, followlinks=False):
        dirs.sort()
        for name in sorted(names):
            path = Path(current) / name
            relative = path.relative_to(root).as_posix()
            if not _allowed(relative):
                raise ValueError(f"unapproved distribution path: {relative}")
            info = path.lstat()
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise ValueError(f"unsafe distribution file: {relative}")
            if len(result) >= _MAX_ENTRIES or info.st_size > _MAX_ARCHIVE:
                raise ValueError("distribution size or count exceeded")
            fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
            try:
                opened = os.fstat(fd)
                if not stat.S_ISREG(opened.st_mode) or opened.st_nlink != 1:
                    raise ValueError(f"unsafe opened file: {relative}")
                with os.fdopen(fd, "rb", closefd=False) as file:
                    data = file.read(_MAX_ARCHIVE + 1)
            finally:
                os.close(fd)
            if len(data) != info.st_size or len(data) > _MAX_ARCHIVE:
                raise ValueError(f"staging file changed or too large: {relative}")
            result[relative] = data
    if not result or sum(map(len, result.values())) > _MAX_ARCHIVE:
        raise ValueError("invalid or excessive staged content")
    return result


def create_bundle(staging: Path, destination: Path) -> BundleResult:
    """Create an archive exclusively, without overwriting an existing file."""
    if not audit_distribution(staging).passed:
        return BundleResult(False, ("staging security audit failed",), 0)
    try:
        entries = _entries(staging)
        manifest = {
            "schema_version": 1,
            "kind": "sg08-client-component",
            "files": [{"path": name, "sha256": hashlib.sha256(data).hexdigest(),
                       "size": len(data)} for name, data in sorted(entries.items())],
        }
        content = dict(entries)
        content[_MANIFEST] = _canonical(manifest)
        if destination.is_symlink():
            raise ValueError("destination is a symlink")
        with destination.open("xb") as output:
            try:
                with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_STORED) as zf:
                    for name, data in sorted(content.items()):
                        info = zipfile.ZipInfo(name, date_time=(2020, 1, 1, 0, 0, 0))
                        info.external_attr = 0o100644 << 16
                        info.compress_type = zipfile.ZIP_STORED
                        zf.writestr(info, data)
            except BaseException:
                destination.unlink(missing_ok=True)
                raise
        return verify_bundle(destination)
    except (OSError, ValueError, zipfile.BadZipFile) as exc:
        return BundleResult(False, (str(exc),), 0)


def verify_bundle(archive: Path) -> BundleResult:
    """Check member names, deterministic manifest and file hashes."""
    try:
        if archive.is_symlink() or archive.stat().st_size > _MAX_ARCHIVE * 2:
            raise ValueError("unsafe or oversized archive")
        with zipfile.ZipFile(archive) as zf:
            infos = zf.infolist()
            names = [info.filename for info in infos]
            if (not infos or len(infos) > _MAX_ENTRIES + 1
                    or len(names) != len(set(names)) or names.count(_MANIFEST) != 1):
                raise ValueError("invalid archive member set")
            for info in infos:
                if info.filename != _MANIFEST and not _allowed(info.filename):
                    raise ValueError("unapproved member name")
                mode = info.external_attr >> 16
                if info.is_dir() or stat.S_IFMT(mode) != stat.S_IFREG:
                    raise ValueError("non-regular member")
                if info.file_size > _MAX_ARCHIVE or info.compress_type != 0:
                    raise ValueError("unsafe member size or encoding")
            raw = zf.read(_MANIFEST)
            if len(raw) > _MAX_ARCHIVE:
                raise ValueError("oversized manifest")
            manifest = json.loads(raw)
            if not isinstance(manifest, dict) or raw != _canonical(manifest):
                raise ValueError("noncanonical manifest")
            if set(manifest) != {"schema_version", "kind", "files"}:
                raise ValueError("unexpected manifest fields")
            if type(manifest["schema_version"]) is not int or manifest["schema_version"] != 1:
                raise ValueError("unsupported manifest version")
            if manifest["kind"] != "sg08-client-component":
                raise ValueError("wrong package type")
            records = manifest["files"]
            if not isinstance(records, list) or not records or len(records) != len(infos) - 1:
                raise ValueError("invalid manifest records")
            total = 0
            verified: list[str] = []
            for item in records:
                if not isinstance(item, dict) or set(item) != {"path", "sha256", "size"}:
                    raise ValueError("invalid manifest record")
                name, size, digest = item["path"], item["size"], item["sha256"]
                if (not isinstance(name, str) or not _allowed(name)
                        or type(size) is not int or not 0 <= size <= _MAX_ARCHIVE
                        or not isinstance(digest, str) or len(digest) != 64):
                    raise ValueError("invalid manifest values")
                total += size
                if total > _MAX_ARCHIVE:
                    raise ValueError("excessive bundle content")
                payload = zf.read(name)
                if len(payload) != size or hashlib.sha256(payload).hexdigest() != digest:
                    raise ValueError("hash or length mismatch")
                verified.append(name)
            if verified != sorted(verified) or set(verified) != set(names) - {_MANIFEST}:
                raise ValueError("manifest coverage or ordering mismatch")
            return BundleResult(True, (), len(verified))
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError,
            zipfile.BadZipFile, RuntimeError) as exc:
        return BundleResult(False, (str(exc),), 0)
