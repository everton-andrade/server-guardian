"""Read-only technical review of two previously archived SG07 baselines.

Local hash validation is not remote attestation and cannot replace M00.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .audit_quality import assess_comparison
from .baseline import _read_original, apply_suppressions
from .benchmark import compare_audits
from .evidence_verifier import verify_baseline_archive
from .history import export_audit


class ReviewError(ValueError):
    """Invalid archive, policy or comparison."""


def _document(path: Path) -> dict[str, Any]:
    try:
        payload, _ = _read_original(path)
        document = json.loads(payload)
    except (OSError, ValueError, UnicodeDecodeError) as exc:
        raise ReviewError("unsafe_or_invalid_json") from exc
    if not isinstance(document, dict):
        raise ReviewError("json_must_be_object")
    return document


def _approvals(path: Path | None) -> list[dict[str, str]]:
    if path is None:
        return []
    document = _document(path)
    if set(document) != {"schema_version", "suppressions"}:
        raise ReviewError("invalid_suppression_policy")
    if document["schema_version"] != "sg07-suppressions-1":
        raise ReviewError("unsupported_suppression_schema")
    entries = document["suppressions"]
    if not isinstance(entries, list) or len(entries) > 1000:
        raise ReviewError("invalid_suppression_entries")
    return entries


def review_archives(
    before: Path,
    after: Path,
    output_root: Path,
    review_id: str,
    suppression_policy: Path | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Verify originals, compare findings and create an exclusive review export."""
    for label, archive in (("before", before), ("after", after)):
        check = verify_baseline_archive(archive)
        if not check.valid:
            raise ReviewError(f"{label}_archive_integrity_failed:{','.join(check.issues)}")
    first = _document(before / "baseline.json")
    second = _document(after / "baseline.json")
    benchmark = compare_audits(first, second)
    quality = assess_comparison(first, second)
    current = now or datetime.now(timezone.utc)
    notifications = apply_suppressions(benchmark, _approvals(suppression_policy), current)
    document: dict[str, Any] = {
        "schema_version": "sg07-review-1",
        "server_id": benchmark["server_id"],
        "created_at": current.isoformat(),
        "source": "ARCHIVED_BASELINES",
        "remote_authenticity": "NOT_VERIFIED",
        "local_archive_integrity": "PASS",
        "benchmark": benchmark,
        "quality": quality,
        "notifications": notifications["notifications"],
        "suppression_policy": "ANNOTATIONS_ONLY",
    }
    target = export_audit(output_root, review_id, document)
    return {
        "status": "REVIEW_EXPORTED_UNVERIFIED_REMOTE",
        "output": str(target),
        "quality_status": quality["quality_status"],
        "regression_status": benchmark["regression_status"],
        "active_notifications": sum(
            item["notification"] == "ACTIVE" for item in notifications["notifications"]
        ),
        "suppressed_notifications": sum(
            item["notification"] == "SUPPRESSED" for item in notifications["notifications"]
        ),
        "remote_authenticity": "NOT_VERIFIED",
    }
