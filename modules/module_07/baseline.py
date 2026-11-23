"""Offline Lynis evidence ingestion; does not execute host commands."""
from __future__ import annotations

import hashlib
import html
import json
import os
import re
import stat
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import UUID

MAX_FILE_BYTES = 32 * 1024 * 1024
INDEX_RE = re.compile(r"^[0-9]{1,3}$")
HEX_RE = re.compile(r"^[a-f0-9]{64}$")


class BaselineError(ValueError):
    """Evidence was absent, unsafe or inconsistent."""


def _read_original(path: Path) -> tuple[bytes, dict[str, Any]]:
    """Read only regular files without following a final symlink."""
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(path, flags)
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode):
            raise BaselineError("Evidence is not a regular file")
        if before.st_size > MAX_FILE_BYTES:
            raise BaselineError("Evidence file too large")
        digest = hashlib.sha256()
        parts: list[bytes] = []
        size = 0
        while True:
            chunk = os.read(fd, 65536)
            if not chunk:
                break
            size += len(chunk)
            if size > MAX_FILE_BYTES:
                raise BaselineError("Evidence file too large")
            digest.update(chunk)
            parts.append(chunk)
        after = os.fstat(fd)
        if (before.st_dev, before.st_ino, before.st_size,
                before.st_mtime_ns, before.st_ctime_ns) != (
                after.st_dev, after.st_ino, after.st_size,
                after.st_mtime_ns, after.st_ctime_ns):
            raise BaselineError("Evidence changed during reading")
        return b"".join(parts), {
            "filename": path.name,
            "size": size,
            "sha256": digest.hexdigest(),
        }
    finally:
        os.close(fd)


def _values(payload: bytes) -> dict[str, list[str]]:
    """Parse Lynis report.dat repeated key/value records losslessly in memory."""
    try:
        text = payload.decode("utf-8")
    except UnicodeError as error:
        raise BaselineError("Report is not UTF-8") from error
    values: dict[str, list[str]] = {}
    for line in text.splitlines():
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        if not key or not re.fullmatch(r"[A-Za-z0-9_]+(?:\[\])?", key):
            continue
        values.setdefault(key, []).append(value)
    return values


def _scalar(values: dict[str, list[str]], key: str) -> str | None:
    matches = values.get(key, [])
    if len(matches) != 1:
        return None
    return matches[0]


def _index(values: dict[str, list[str]]) -> int | None:
    value = _scalar(values, "hardening_index")
    if value is None or not INDEX_RE.fullmatch(value):
        return None
    number = int(value)
    return number if 0 <= number <= 100 else None


def _json_bytes(value: dict[str, Any]) -> bytes:
    return (json.dumps(value, ensure_ascii=False, sort_keys=True,
                       indent=2, allow_nan=False) + "\n").encode("utf-8")


def _html_bytes(value: dict[str, Any]) -> bytes:
    body = html.escape(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                  indent=2, allow_nan=False))
    return ("<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\">"
            "<title>SG07 Baseline</title></head><body><h1>SG07 Baseline</h1>"
            f"<pre>{body}</pre></body></html>\n").encode("utf-8")


def _write_new(path: Path, payload: bytes) -> None:
    """Create a new file exclusively; never overwrite a preexisting artifact."""
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(fd, "wb") as output:
            output.write(payload)
            output.flush()
            os.fsync(output.fileno())
    except BaseException:
        path.unlink(missing_ok=True)
        raise


def build_baseline(report: Path, log: Path, server_id: str,
                   inventory: dict[str, Any] | None = None) -> dict[str, Any]:
    """Collect a baseline from already transported original Lynis files."""
    try:
        server_id = str(UUID(server_id))
    except ValueError as error:
        raise BaselineError("Invalid server UUID") from error
    if report.resolve() == log.resolve():
        raise BaselineError("Original report and log must differ")
    report_raw, report_meta = _read_original(report)
    _, log_meta = _read_original(log)
    values = _values(report_raw)
    index = _index(values)
    version = _scalar(values, "lynis_version")
    warnings = values.get("warning[]", [])
    suggestions = values.get("suggestion[]", [])
    # Lynis reports may use alternative key conventions; preserve all parsed
    # records so unknown fields are not silently discarded.
    warnings = warnings or values.get("warning", [])
    suggestions = suggestions or values.get("suggestion", [])
    problems: list[str] = []
    if index is None:
        problems.append("hardening_index_missing_or_invalid")
    if not version:
        problems.append("lynis_version_missing")
    if not report_raw:
        problems.append("empty_report")
    return {
        "schema_version": "sg07-baseline-1",
        "collected_at": datetime.now(timezone.utc).isoformat(),
        "server_id": server_id,
        "execution": {"status": "external_unverified", "authorized": False,
                      "signed": False},
        "inventory": inventory,
        "lynis": {"version": version, "hardening_index": index,
                  "warnings": warnings, "suggestions": suggestions,
                  "records": values},
        "original_files": {"report_dat": report_meta, "lynis_log": log_meta},
        "coverage": {"status": "INCOMPLETE" if problems else "PARTIAL",
                     "reasons": problems + ["remote_execution_unverified"]},
    }


def save_baseline(value: dict[str, Any], output: Path) -> None:
    """Save JSON and HTML to a new output directory (no overwrite)."""
    if output.exists() or output.is_symlink():
        raise BaselineError("Baseline output already exists")
    output.mkdir(mode=0o700, parents=False)
    _write_new(output / "baseline.json", _json_bytes(value))
    _write_new(output / "baseline.html", _html_bytes(value))


def compare(before: dict[str, Any], after: dict[str, Any]) -> dict[str, Any]:
    """Compare same-server Lynis records while retaining independent regressions."""
    if before.get("server_id") != after.get("server_id"):
        raise BaselineError("Cannot compare different servers")
    first = before["lynis"]
    second = after["lynis"]
    old_index, new_index = first.get("hardening_index"), second.get("hardening_index")
    delta = (new_index - old_index if type(old_index) is int
             and type(new_index) is int else None)
    old_warnings = set(first.get("warnings", []))
    new_warnings = set(second.get("warnings", []))
    return {
        "server_id": before["server_id"],
        "hardening_index_delta": delta,
        "new_warnings": sorted(new_warnings - old_warnings),
        "resolved_warnings": sorted(old_warnings - new_warnings),
        "regression_status": "DETECTED" if new_warnings - old_warnings else "UNKNOWN",
        "note": "Warnings are not a complete per-control regression model.",
    }


def verify_files(value: dict[str, Any], report: Path, log: Path) -> bool:
    """Verify individual original-file hashes against saved metadata."""
    try:
        for name, path in (("report_dat", report), ("lynis_log", log)):
            _, actual = _read_original(path)
            expected = value["original_files"][name]
            if not HEX_RE.fullmatch(expected["sha256"]):
                return False
            if actual != expected:
                return False
        return True
    except (OSError, ValueError, KeyError, TypeError):
        return False


def archive_originals(value: dict[str, Any], report: Path, log: Path,
                      output: Path) -> None:
    """Preserve exact original bytes alongside a previously saved baseline."""
    for name, source in (("report_dat", report), ("lynis_log", log)):
        payload, meta = _read_original(source)
        if meta != value["original_files"][name]:
            raise BaselineError("Evidence changed since baseline creation")
        _write_new(output / (name + ".original"), payload)


def apply_suppressions(comparison: dict[str, Any],
                       approvals: list[dict[str, str]],
                       now: datetime | None = None) -> dict[str, Any]:
    """Annotate notifications without changing the technical findings."""
    current = now or datetime.now(timezone.utc)
    if current.tzinfo is None:
        raise BaselineError("Suppression clock must be timezone-aware")
    seen: set[str] = set()
    approved: dict[str, dict[str, str]] = {}
    for item in approvals:
        if not isinstance(item, dict):
            raise BaselineError("Invalid approval")
        required = {"warning", "approver", "reason", "expires_at"}
        if set(item) != required or any(
                not isinstance(item[key], str) or not item[key].strip()
                for key in required):
            raise BaselineError("Approval requires all fields")
        warning = item["warning"]
        if warning in seen:
            raise BaselineError("Duplicate warning suppression")
        seen.add(warning)
        try:
            expiry = datetime.fromisoformat(item["expires_at"].replace("Z", "+00:00"))
        except ValueError as error:
            raise BaselineError("Invalid approval expiry") from error
        if expiry.tzinfo is None:
            raise BaselineError("Approval must have timezone")
        if expiry > current:
            approved[warning] = item
    result = dict(comparison)
    result["notifications"] = [
        {"warning": warning,
         "notification": "SUPPRESSED" if warning in approved else "ACTIVE",
         "approval": approved.get(warning)}
        for warning in comparison["new_warnings"]
    ]
    return result
