"""Read-only verification of archived SG07 baseline evidence.

Local hashes validate consistency, not remote provenance or authenticity.
Only M00 can authenticate remote execution and attest the source evidence.
"""
from __future__ import annotations

import hashlib
import html
import json
import os
import re
import stat
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from uuid import UUID

MAX_ORIGINAL_BYTES = 32 * 1024 * 1024
MAX_DOCUMENT_BYTES = 16 * 1024 * 1024
HASH_PATTERN = re.compile(r"[0-9a-f]{64}\Z")


class EvidenceVerificationError(ValueError):
    """Evidence cannot be inspected reliably."""


@dataclass(frozen=True)
class VerificationResult:
    """Evidence inspection result, explicitly not an M00 signature check."""

    valid: bool
    checked_files: tuple[str, ...]
    issues: tuple[str, ...]
    authenticity: str = "NOT_VERIFIED_BY_M00"

    def to_dict(self) -> dict[str, Any]:
        """Return a serialization-friendly, immutable-by-convention value."""
        return {
            "schema_version": "sg07-evidence-verification-1",
            "valid": self.valid,
            "checked_files": list(self.checked_files),
            "issues": list(self.issues),
            "authenticity": self.authenticity,
        }


def _read_regular(path: Path, limit: int) -> bytes:
    """Read bounded, stable bytes without following a final symlink."""
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_size > limit:
            raise EvidenceVerificationError("unsafe_or_oversized_file")
        chunks: list[bytes] = []
        total = 0
        while True:
            chunk = os.read(fd, 65536)
            if not chunk:
                break
            total += len(chunk)
            if total > limit:
                raise EvidenceVerificationError("file_exceeds_limit")
            chunks.append(chunk)
        after = os.fstat(fd)
        identity_before = (
            before.st_dev, before.st_ino, before.st_size,
            before.st_mtime_ns, before.st_ctime_ns,
        )
        identity_after = (
            after.st_dev, after.st_ino, after.st_size,
            after.st_mtime_ns, after.st_ctime_ns,
        )
        if identity_before != identity_after:
            raise EvidenceVerificationError("file_changed_while_reading")
        return b"".join(chunks)
    finally:
        os.close(fd)


def _unique_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise EvidenceVerificationError("duplicate_json_key")
        result[key] = value
    return result


def _reject_constant(value: str) -> None:
    raise EvidenceVerificationError("nonfinite_json_number")


def _load_baseline(content: bytes) -> dict[str, Any]:
    try:
        data = json.loads(
            content, object_pairs_hook=_unique_pairs,
            parse_constant=_reject_constant,
        )
    except (UnicodeError, ValueError, TypeError) as exc:
        raise EvidenceVerificationError("invalid_baseline_json") from exc
    if not isinstance(data, dict) or data.get("schema_version") != "sg07-baseline-1":
        raise EvidenceVerificationError("unsupported_baseline_schema")
    try:
        identity = data["server_id"]
        if not isinstance(identity, str) or str(UUID(identity)) != identity:
            raise ValueError("noncanonical_server_id")
    except (KeyError, ValueError, TypeError) as exc:
        raise EvidenceVerificationError("invalid_server_id") from exc
    return data


def _expected_html(document: dict[str, Any]) -> bytes:
    body = html.escape(json.dumps(
        document, ensure_ascii=False, sort_keys=True, indent=2,
        allow_nan=False,
    ))
    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<title>SG07 Baseline</title></head><body><h1>SG07 Baseline</h1>'
        f'<pre>{body}</pre></body></html>\n'
    ).encode("utf-8")


def _check_original(
    document: dict[str, Any], root: Path, name: str, filename: str,
) -> None:
    files = document.get("original_files")
    if not isinstance(files, dict):
        raise EvidenceVerificationError("missing_original_file_metadata")
    entry = files.get(name)
    if not isinstance(entry, dict):
        raise EvidenceVerificationError("missing_original_file_metadata")
    digest = entry.get("sha256")
    size = entry.get("size")
    original_name = entry.get("filename")
    if not isinstance(digest, str) or HASH_PATTERN.fullmatch(digest) is None:
        raise EvidenceVerificationError("invalid_sha256_metadata")
    if type(size) is not int or not 0 <= size <= MAX_ORIGINAL_BYTES:
        raise EvidenceVerificationError("invalid_original_size")
    if not isinstance(original_name, str) or not original_name:
        raise EvidenceVerificationError("invalid_original_filename")
    if Path(original_name).name != original_name or original_name in {".", ".."}:
        raise EvidenceVerificationError("unsafe_original_filename")
    content = _read_regular(root / filename, MAX_ORIGINAL_BYTES)
    if len(content) != size or hashlib.sha256(content).hexdigest() != digest:
        raise EvidenceVerificationError("original_sha256_or_size_mismatch")


def verify_baseline_archive(root: Path) -> VerificationResult:
    """Verify an archived baseline without modifying any file or directory.

    Issues are deliberately generic to avoid exposing host paths in reports.
    Even a valid result is NOT proof of an authenticated remote audit.
    """
    checked: list[str] = []
    issues: list[str] = []
    if root.is_symlink() or not root.is_dir():
        return VerificationResult(False, (), ("unsafe_archive_directory",))
    try:
        content = _read_regular(root / "baseline.json", MAX_DOCUMENT_BYTES)
        document = _load_baseline(content)
        checked.append("baseline.json")
    except (OSError, EvidenceVerificationError) as exc:
        return VerificationResult(False, tuple(checked), (_issue(exc),))
    try:
        html_content = _read_regular(root / "baseline.html", MAX_DOCUMENT_BYTES)
        if html_content != _expected_html(document):
            raise EvidenceVerificationError("html_json_mismatch")
        checked.append("baseline.html")
    except (OSError, EvidenceVerificationError) as exc:
        issues.append(_issue(exc))
    for key, filename in (
        ("report_dat", "report_dat.original"),
        ("lynis_log", "lynis_log.original"),
    ):
        try:
            _check_original(document, root, key, filename)
            checked.append(filename)
        except (OSError, EvidenceVerificationError) as exc:
            issues.append(f"{key}:{_issue(exc)}")
    return VerificationResult(not issues, tuple(checked), tuple(issues))


def _issue(exc: Exception) -> str:
    if isinstance(exc, EvidenceVerificationError):
        return str(exc)
    return "missing_or_unreadable_evidence"
