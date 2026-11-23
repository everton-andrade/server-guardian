"""Independently reconcile archived normalized Lynis fields with original bytes.

Consistency and SHA-256 are not M00 authenticity verification. No privileged work.
"""
from __future__ import annotations

import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .baseline import _values
from .evidence_verifier import (
    MAX_DOCUMENT_BYTES,
    MAX_ORIGINAL_BYTES,
    _load_baseline,
    _read_regular,
    verify_baseline_archive,
)
from .history import export_audit
from .lynis_parser import LynisParseError, parse_report


class SemanticAuditError(ValueError):
    """Archive cannot be trusted for a semantic audit."""


def _original_findings(records: dict[str, list[str]], field: str) -> list[str]:
    # Existing baseline encoder prefers the [] variant, then the scalar form.
    return records.get(f"{field}[]", []) or records.get(field, [])


def _differences(document: dict[str, Any], original: bytes) -> tuple[list[str], dict[str, Any]]:
    try:
        parsed = parse_report(original)
        records = _values(original)
    except (UnicodeError, LynisParseError) as exc:
        raise SemanticAuditError("original_report_unparseable") from exc
    lynis = document.get("lynis")
    if not isinstance(lynis, dict):
        raise SemanticAuditError("baseline_missing_lynis")
    problems: list[str] = []
    if lynis.get("hardening_index") != parsed.hardening_index or (
        type(lynis.get("hardening_index")) is not int
        and lynis.get("hardening_index") is not None
    ):
        problems.append("hardening_index_mismatch")
    if lynis.get("version") != parsed.version:
        problems.append("lynis_version_mismatch")
    if lynis.get("records") != records:
        problems.append("lynis_records_mismatch")
    for key in ("warning", "suggestion"):
        published = lynis.get(key + "s")
        expected = _original_findings(records, key)
        if (
            not isinstance(published, list)
            or any(not isinstance(item, str) for item in published)
            or Counter(published) != Counter(expected)
        ):
            problems.append(key + "s_mismatch")
    if parsed.problems:
        problems.append("original_report_incomplete")
    return problems, {
        "hardening_index": parsed.hardening_index,
        "lynis_version": parsed.version,
        "warnings": len(parsed.warnings),
        "suggestions": len(parsed.suggestions),
        "tests_executed_declared": len(parsed.tests_executed),
        "tests_skipped_declared": len(parsed.tests_skipped),
        "parser_problems": list(parsed.problems),
        "test_result_limitation": "Execution is not proof of PASS or FAIL",
    }


def inspect_archive(archive: Path) -> dict[str, Any]:
    """Reject invalid hashes; independently cross-check published Lynis data."""
    integrity = verify_baseline_archive(archive)
    if not integrity.valid:
        raise SemanticAuditError("archive_integrity_failed:" + ",".join(integrity.issues))
    try:
        document = _load_baseline(_read_regular(archive / "baseline.json", MAX_DOCUMENT_BYTES))
        original = _read_regular(archive / "report_dat.original", MAX_ORIGINAL_BYTES)
    except (OSError, ValueError) as exc:
        raise SemanticAuditError("archive_changed_while_inspecting") from exc
    mismatches, observations = _differences(document, original)
    return {
        "schema_version": "sg07-semantic-inspection-1",
        "server_id": document["server_id"],
        "archive_integrity": "PASS",
        "semantic_consistency": "FAIL" if mismatches else "PASS",
        "issues": mismatches,
        "observations": observations,
        "remote_authenticity": "NOT_VERIFIED",
        "source": "ARCHIVED_LYNIS_ORIGINALS",
        "scope": "Offline reconciliation; not an authenticated audit",
    }


def export_inspection(archive: Path, output_root: Path, inspection_id: str) -> dict[str, Any]:
    """Emit a new, locally verifiable JSON/HTML inspection export."""
    findings = inspect_archive(archive)
    document = dict(findings)
    document["created_at"] = datetime.now(timezone.utc).isoformat()
    destination = export_audit(output_root, inspection_id, document)
    return {
        "status": "CONSISTENT_UNVERIFIED_REMOTE" if not findings["issues"] else "SEMANTIC_MISMATCH",
        "output": str(destination),
        "semantic_consistency": findings["semantic_consistency"],
        "remote_authenticity": "NOT_VERIFIED",
        "issues": findings["issues"],
        "hardening_index": findings["observations"]["hardening_index"],
    }
