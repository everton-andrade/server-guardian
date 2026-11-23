"""Exact, versioned artifact binding for an SG02 evidence set.

This file is deliberately a standalone helper: module_02/evidence.py already
exists, so converting evidence/ to a Python package would break old imports.
"""
from __future__ import annotations

import hashlib
import os
import stat
from pathlib import Path
import uuid
from typing import Any

from modules.module_02.client_evidence import verify_report
from modules.module_02.client_final import build_final_report
from modules.module_02.evidence import canonical_bytes


def sha256(value: dict[str, Any]) -> str:
    """Hash the canonical JSON representation of an artifact."""
    return hashlib.sha256(canonical_bytes(value)).hexdigest()


def artifact_digest(path: Path, max_bytes: int = 32 * 1024 * 1024) -> str:
    """SHA-256 of exact stored bytes; reject symlinks/non-regular/oversize."""
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    fd = os.open(path, flags)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_size > max_bytes:
            raise ValueError("Invalid artifact file")
        digest = hashlib.sha256()
        total = 0
        while True:
            chunk = os.read(fd, min(65536, max_bytes - total + 1))
            if not chunk:
                return digest.hexdigest()
            total += len(chunk)
            if total > max_bytes:
                raise ValueError("Artifact exceeds limit")
            digest.update(chunk)
    finally:
        os.close(fd)


def stored_hashes(paths: dict[str, Path]) -> dict[str, str]:
    """Bind the original immutable-by-policy on-disk SG02 artifacts."""
    if set(paths) != {"before", "after", "evidence", "declaration", "report"}:
        raise ValueError("Unexpected artifact set")
    return {name: artifact_digest(paths[name]) for name in sorted(paths)}


def build_manifest(
    before: dict[str, Any],
    after: dict[str, Any],
    evidence: dict[str, Any],
    declaration: dict[str, Any],
    client_report: str,
    execution_id: str,
    disk_sha256: dict[str, str] | None = None,
    context: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Recompute every cross-artifact link, failing on inconsistent inputs."""
    if str(uuid.UUID(execution_id)) != execution_id:
        raise ValueError("Execution ID must be a canonical UUID")
    if before.get("root") != after.get("root"):
        raise ValueError("Snapshot roots differ")
    if not verify_report(evidence, before, after):
        raise ValueError("Comparison/evidence does not match snapshots")
    if client_report != build_final_report(before, after, evidence, declaration, context):
        raise ValueError("Customer report does not match evidence")
    if disk_sha256 is not None:
        if set(disk_sha256) != {"before", "after", "evidence", "declaration", "report"}:
            raise ValueError("Incomplete file binding")
        if any(len(value) != 64 or any(char not in "0123456789abcdef" for char in value)
               for value in disk_sha256.values()):
            raise ValueError("Invalid file hash")
    return {
        "schema_version": "sg02-signed-manifest-2" if disk_sha256 else "sg02-signed-manifest-1",
        **({"stored_artifacts_sha256": disk_sha256} if disk_sha256 else {}),
        "execution_id": execution_id,
        **({"signed_context_sha256": sha256(context)}
           if context is not None else {}),
        "before_sha256": sha256(before),
        "after_sha256": sha256(after),
        "comparison_sha256": sha256(evidence["comparison"]),
        "evidence_sha256": sha256(evidence),
        "declaration_sha256": sha256(declaration),
        "client_report_sha256": hashlib.sha256(
            client_report.encode("utf-8")
        ).hexdigest(),
        "authorization_verified": False,
    }
