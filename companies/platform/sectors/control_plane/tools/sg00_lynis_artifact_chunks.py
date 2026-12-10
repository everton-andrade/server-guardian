"""Bounded, read-only chunk protocol for broker-owned Lynis evidence files.

No socket or SSH integration. The eventual broker must authorize each read,
validate the same server/execution and sign the complete file manifest.
"""
from __future__ import annotations

import base64
import binascii
import hashlib
import os
from pathlib import Path
import stat
from typing import Any
from uuid import UUID

ARTIFACTS = frozenset({"lynis.log", "lynis-report.dat"})
MAX_FILE = 32 * 1024 * 1024
CHUNK_SIZE = 4096


class ArtifactDenied(ValueError):
    """Artifact is missing, unsafe or fails integrity checks."""


def _uuid(value: str) -> None:
    if not isinstance(value, str):
        raise ArtifactDenied("Invalid execution ID")
    try:
        if str(UUID(value)) != value:
            raise ArtifactDenied("Noncanonical execution ID")
    except ValueError as exc:
        raise ArtifactDenied("Invalid execution ID") from exc


def _safe_file(root: Path, execution_id: str, filename: str) -> int:
    _uuid(execution_id)
    if filename not in ARTIFACTS:
        raise ArtifactDenied("Artifact not allowlisted")
    root_info = root.lstat()
    if not stat.S_ISDIR(root_info.st_mode) or root_info.st_mode & 0o077:
        raise ArtifactDenied("Unsafe evidence root")
    directory = root / execution_id
    info = directory.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_mode & 0o077:
        raise ArtifactDenied("Unsafe execution directory")
    fd = os.open(directory / filename, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    try:
        file_info = os.fstat(fd)
        if (not stat.S_ISREG(file_info.st_mode) or
                file_info.st_mode & 0o077 or
                not 0 < file_info.st_size <= MAX_FILE):
            raise ArtifactDenied("Unsafe artifact")
    except BaseException:
        os.close(fd)
        raise
    return fd


def manifest(root: Path, execution_id: str, filename: str) -> dict[str, Any]:
    """Hash stored bytes with bounded memory; caller must sign the result."""
    fd = _safe_file(root, execution_id, filename)
    try:
        total = 0
        digest = hashlib.sha256()
        while True:
            data = os.read(fd, CHUNK_SIZE)
            if not data:
                break
            total += len(data)
            if total > MAX_FILE:
                raise ArtifactDenied("Artifact changed or too large")
            digest.update(data)
        return {"execution_id": execution_id, "filename": filename,
                "size": total, "sha256": digest.hexdigest(),
                "chunk_size": CHUNK_SIZE,
                "chunks": (total + CHUNK_SIZE - 1) // CHUNK_SIZE}
    finally:
        os.close(fd)


def read_chunk(root: Path, execution_id: str, filename: str,
               index: int, expected_sha256: str, expected_size: int) -> dict[str, Any]:
    """Read one checked block. Never consider a block authenticated by itself."""
    if (type(index) is not int or index < 0 or
            type(expected_size) is not int or not 0 < expected_size <= MAX_FILE or
            type(expected_sha256) is not str or
            len(expected_sha256) != 64 or
            any(c not in "0123456789abcdef" for c in expected_sha256)):
        raise ArtifactDenied("Invalid chunk request")
    offset = index * CHUNK_SIZE
    if offset >= expected_size:
        raise ArtifactDenied("Chunk index out of range")
    fd = _safe_file(root, execution_id, filename)
    try:
        info = os.fstat(fd)
        if info.st_size != expected_size:
            raise ArtifactDenied("Artifact size changed")
        os.lseek(fd, offset, os.SEEK_SET)
        data = os.read(fd, min(CHUNK_SIZE, expected_size - offset))
        if len(data) != min(CHUNK_SIZE, expected_size - offset):
            raise ArtifactDenied("Incomplete chunk")
    finally:
        os.close(fd)
    return {"index": index, "data_base64": base64.b64encode(data).decode("ascii"),
            "expected_sha256": expected_sha256, "expected_size": expected_size}


def verify_assembled(blocks: list[dict[str, Any]], declared: dict[str, Any]) -> bytes:
    """Reject missing, reordered, corrupt blocks and mismatched complete digest."""
    if (type(declared.get("size")) is not int or
            type(declared.get("chunks")) is not int or
            type(declared.get("sha256")) is not str or
            len(blocks) != declared["chunks"] or not 0 < declared["size"] <= MAX_FILE):
        raise ArtifactDenied("Invalid signed manifest metadata")
    output = bytearray()
    for position, block in enumerate(blocks):
        if type(block) is not dict or type(block.get("index")) is not int or block["index"] != position:
            raise ArtifactDenied("Unexpected chunk sequence")
        try:
            data = base64.b64decode(block["data_base64"], validate=True)
        except (ValueError, KeyError, TypeError, binascii.Error) as exc:
            raise ArtifactDenied("Invalid chunk encoding") from exc
        if not data or len(data) > CHUNK_SIZE:
            raise ArtifactDenied("Invalid chunk length")
        output.extend(data)
        if len(output) > declared["size"]:
            raise ArtifactDenied("Excessive artifact bytes")
    if (len(output) != declared["size"] or
            hashlib.sha256(output).hexdigest() != declared["sha256"]):
        raise ArtifactDenied("Artifact digest mismatch")
    return bytes(output)
