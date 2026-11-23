"""Append-only local archive of SG03 authenticated assessment outputs.

This archive preserves SG00-signed bytes, but does not sign or independently
attest the archive itself. Its verification is integrity-only.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import stat
from typing import Any, Mapping
from uuid import uuid4

MAX_REPORT = 300_000
FILES = ("report.json", "manifest.json")


class ArchiveError(ValueError):
    """Input or archive integrity failure."""


def _canonical(obj: Mapping[str, Any]) -> bytes:
    try:
        return (json.dumps(obj, sort_keys=True, separators=(",", ":"),
                           ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")
    except (ValueError, TypeError) as exc:
        raise ArchiveError("Invalid JSON document") from exc


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _validate_report(report: Mapping[str, Any]) -> bytes:
    if (not isinstance(report, dict)
            or report.get("module_id") != "03"
            or report.get("assessment") != "kernel_authenticated_read_merge"
            or report.get("changes_performed") is not False
            or report.get("execution_authorized") is not False):
        raise ArchiveError("Unexpected report scope")
    evidence = report.get("evidence")
    if not isinstance(evidence, dict) or set(evidence) != {
        "fs.protected_hardlinks", "fs.protected_symlinks"
    }:
        raise ArchiveError("Incomplete evidence inventory")
    if report.get("e2e_status") != "VERIFIED" or report.get("authenticated_count") != 2:
        raise ArchiveError("Only independently verified reports may be archived")
    import base64
    import binascii
    for item in evidence.values():
        if not isinstance(item, dict) or item.get("verification") != "VERIFIED":
            raise ArchiveError("Unverified evidence")
        for label in ("request", "response"):
            try:
                encoded = item[f"{label}_b64"]
                if type(encoded) is not str:
                    raise ArchiveError("Invalid evidence encoding")
                raw = base64.b64decode(encoded, validate=True)
            except (KeyError, ValueError, binascii.Error) as exc:
                raise ArchiveError("Malformed evidence") from exc
            if not raw or _sha256(raw) != item.get(f"{label}_sha256"):
                raise ArchiveError("Evidence hash mismatch")
    raw_report = _canonical(report)
    if len(raw_report) > MAX_REPORT:
        raise ArchiveError("Report too large")
    return raw_report


def _safe_parent(parent: Path) -> None:
    if parent.is_symlink() or not parent.is_dir():
        raise ArchiveError("Archive parent must be an existing real directory")
    info = parent.stat()
    if info.st_uid != os.getuid() or info.st_mode & stat.S_IWOTH:
        raise ArchiveError("Archive parent must be owned by caller and not world-writable")


def _write_exclusive(directory: Path, name: str, content: bytes) -> None:
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    fd = os.open(directory / name, flags, 0o600)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
    except BaseException:
        raise


def archive_report(report: Mapping[str, Any], parent: Path) -> Path:
    """Persist an already SG00-verified report to a new, unique directory.

    No existing file is overwritten; failure never marks an archive complete.
    Caller must provide a trusted, locally owned destination directory.
    """
    raw_report = _validate_report(report)
    _safe_parent(parent)
    dest = parent / ("sg03-" + uuid4().hex)
    dest.mkdir(mode=0o700)
    manifest = {
        "schema": "sg03.local-evidence-archive.v1",
        "report_file": "report.json",
        "report_sha256": _sha256(raw_report),
        "verification": "SG03_VERIFIED_AT_CREATION",
        "archive_signature": "NONE",
    }
    _write_exclusive(dest, "report.json", raw_report)
    _write_exclusive(dest, "manifest.json", _canonical(manifest))
    fd = os.open(dest, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    return dest


def validate_archive(directory: Path) -> dict[str, Any]:
    """Recheck local integrity; not a substitute for SG00 signature checks."""
    if directory.is_symlink() or not directory.is_dir():
        raise ArchiveError("Invalid archive directory")
    data: dict[str, bytes] = {}
    for name in FILES:
        path = directory / name
        if path.is_symlink() or not path.is_file():
            raise ArchiveError("Missing or redirected archive file")
        if path.stat().st_size > MAX_REPORT:
            raise ArchiveError("Oversized archive file")
        data[name] = path.read_bytes()
    try:
        manifest = json.loads(data["manifest.json"])
        report = json.loads(data["report.json"])
    except (UnicodeError, ValueError) as exc:
        raise ArchiveError("Invalid archived JSON") from exc
    if (type(manifest) is not dict or set(manifest) != {
            "schema", "report_file", "report_sha256", "verification",
            "archive_signature"} or manifest["schema"] != "sg03.local-evidence-archive.v1"
            or manifest["report_file"] != "report.json"
            or manifest["archive_signature"] != "NONE"
            or manifest["verification"] != "SG03_VERIFIED_AT_CREATION"
            or manifest["report_sha256"] != _sha256(data["report.json"])):
        raise ArchiveError("Archive manifest mismatch")
    _validate_report(report)
    return {"status": "INTEGRITY_PASS", "signature_reverified": False,
            "report_sha256": manifest["report_sha256"]}
