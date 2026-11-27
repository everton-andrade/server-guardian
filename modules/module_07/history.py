"""Append-only, locally verifiable history of exported SG07 audit documents.

This is an unsigned index, NOT a substitute for M00 signed evidence receipts.
"""
from __future__ import annotations

import hashlib
import html
import json
import os
import re
import stat
from pathlib import Path
from typing import Any
from uuid import UUID

MAX_JSON_SIZE = 16 * 1024 * 1024
ENTRY_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,95}\Z")


class HistoryError(ValueError):
    """Invalid document, unsafe path, or evidence-integrity failure."""


def _encode(value: dict[str, Any]) -> bytes:
    try:
        encoded = json.dumps(value, sort_keys=True, indent=2,
                             ensure_ascii=False, allow_nan=False).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise HistoryError("invalid_json_document") from exc
    if len(encoded) > MAX_JSON_SIZE:
        raise HistoryError("document_too_large")
    return encoded + b"\n"


def _read_file(path: Path) -> bytes:
    """Reject symlinks and nonregular files; bound reads and detect modifications."""
    descriptor = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    try:
        first = os.fstat(descriptor)
        if not stat.S_ISREG(first.st_mode) or first.st_size > MAX_JSON_SIZE:
            raise HistoryError("unsafe_or_oversized_document")
        chunks: list[bytes] = []
        size = 0
        while True:
            chunk = os.read(descriptor, 65536)
            if not chunk:
                break
            size += len(chunk)
            if size > MAX_JSON_SIZE:
                raise HistoryError("document_too_large")
            chunks.append(chunk)
        last = os.fstat(descriptor)
        first_version = (first.st_dev, first.st_ino, first.st_size,
                         first.st_mtime_ns, first.st_ctime_ns)
        last_version = (last.st_dev, last.st_ino, last.st_size,
                        last.st_mtime_ns, last.st_ctime_ns)
        if first_version != last_version:
            raise HistoryError("document_changed_during_read")
        return b"".join(chunks)
    finally:
        os.close(descriptor)


def _write_new(path: Path, data: bytes) -> None:
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL |
                 getattr(os, "O_NOFOLLOW", 0), 0o600)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
    except BaseException:
        path.unlink(missing_ok=True)
        raise


def _validate_key(audit_id: str, document: dict[str, Any]) -> None:
    if not ENTRY_RE.fullmatch(audit_id) or audit_id in {".", ".."}:
        raise HistoryError("invalid_audit_id")
    server_id = document.get("server_id")
    try:
        if not isinstance(server_id, str) or str(UUID(server_id)) != server_id:
            raise ValueError("invalid server UUID")
    except ValueError as exc:
        raise HistoryError("invalid_server_id") from exc


def export_audit(root: Path, audit_id: str, document: dict[str, Any]) -> Path:
    """Create an audit directory exclusively; do not overwrite existing runs.

    A local SHA-256 manifest covers JSON and HTML. The externally verified M00
    receipt still determines whether the audit may be called authenticated.
    """
    _validate_key(audit_id, document)
    if root.is_symlink() or not root.is_dir():
        raise HistoryError("history_root_must_be_existing_directory")
    target = root / audit_id
    if target.exists() or target.is_symlink():
        raise HistoryError("audit_id_already_exists")
    target.mkdir(mode=0o700)
    json_bytes = _encode(document)
    escaped = html.escape(json_bytes.decode("utf-8"))
    html_bytes = ("<!doctype html><html lang=\"en\"><head>"
                  "<meta charset=\"utf-8\"><title>SG07 Audit</title>"
                  "</head><body><h1>SG07 Audit</h1><pre>" + escaped +
                  "</pre></body></html>\n").encode("utf-8")
    _write_new(target / "audit.json", json_bytes)
    _write_new(target / "audit.html", html_bytes)
    manifest = {
        "schema_version": "sg07-local-manifest-1",
        "audit_id": audit_id,
        "server_id": document["server_id"],
        "authentication": "local_unsigned_only",
        "files": {
            name: {"sha256": hashlib.sha256(raw).hexdigest(), "size": len(raw)}
            for name, raw in (("audit.json", json_bytes),
                              ("audit.html", html_bytes))
        },
    }
    _write_new(target / "manifest.json", _encode(manifest))
    return target


def verify_export(target: Path) -> bool:
    """Validate local export hashes; this does not authenticate the manifest."""
    try:
        if target.is_symlink() or not target.is_dir():
            return False
        data = _read_file(target / "manifest.json")
        manifest = json.loads(data)
        if manifest.get("authentication") != "local_unsigned_only":
            return False
        expected_files = manifest["files"]
        if set(expected_files) != {"audit.json", "audit.html"}:
            return False
        for name, metadata in expected_files.items():
            payload = _read_file(target / name)
            if metadata["sha256"] != hashlib.sha256(payload).hexdigest():
                return False
            if metadata["size"] != len(payload):
                return False
        audit = json.loads(_read_file(target / "audit.json"))
        return audit.get("server_id") == manifest["server_id"]
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return False
