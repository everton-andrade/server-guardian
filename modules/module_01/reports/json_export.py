"""Export validated presentation snapshots without altering audit evidence."""
from __future__ import annotations

import hashlib
import json
import os
from dataclasses import asdict
from pathlib import Path
from typing import Any

from ..models.dashboard import Dashboard
from ..models.history import History
from ..models.license import LicenseSummary
from ..models.security import SecuritySnapshot


class ReportExportError(ValueError):
    """Export failed, and a full report/checksum pair was not confirmed."""


def report_payload(dashboard: Dashboard, security: SecuritySnapshot,
                   history: History, license_data: LicenseSummary) -> dict[str, Any]:
    """Use an allowlisted schema; never copy arbitrary credentials or raw artifacts."""
    return {
        "schema_version": "sg01.presentation_report.v1",
        "assurance": "NOT VERIFIED — PRESENTATION ONLY",
        "inputs": {
            "dashboard": dashboard.source,
            "security": security.source,
            "history": history.source,
            "license": license_data.source,
        },
        "server": dict(dashboard.server),
        "overall_status": dashboard.status,
        "hardening_index": {"status": security.index_status, "value": security.index},
        "risks": [asdict(item) for item in security.findings],
        "operations": [asdict(item) for item in history.operations],
        "license": asdict(license_data),
    }


def _create_private(path: Path, content: bytes) -> None:
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(path, flags, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(content)
        stream.flush()
        os.fsync(stream.fileno())


def export_report(path: Path, payload: dict[str, Any]) -> tuple[Path, str]:
    """Create JSON and SHA-256 sidecar; refuse overwrites and report partial failures."""
    if path.suffix != ".json":
        raise ReportExportError("Output filename must end in .json")
    sha_path = path.with_name(path.name + ".sha256")
    try:
        # Preflight is informational; O_EXCL enforces no overwrite at open time.
        if path.exists() or path.is_symlink() or sha_path.exists() or sha_path.is_symlink():
            raise ReportExportError("Report or checksum already exists")
        content = (json.dumps(payload, sort_keys=True, ensure_ascii=True,
                              separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")
        if len(content) > 512 * 1024:
            raise ReportExportError("Report exceeds size limit")
        checksum = hashlib.sha256(content).hexdigest()
        _create_private(path, content)
        _create_private(sha_path, (checksum + "  " + path.name + "\n").encode("ascii"))
        return sha_path, checksum
    except (OSError, TypeError, ValueError, OverflowError) as exc:
        if isinstance(exc, ReportExportError):
            raise
        raise ReportExportError("Export failed; inspect destination for a partial report") from exc
