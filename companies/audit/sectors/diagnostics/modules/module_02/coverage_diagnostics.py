"""Read-only and privacy-conscious coverage diagnostics for file snapshots."""

from __future__ import annotations

from collections import Counter
from typing import Any


def summarize_coverage(snapshot: dict[str, Any]) -> dict[str, Any]:
    """Count outcomes without exposing file names or sensitive contents."""
    records = snapshot.get("records")
    problems = snapshot.get("problems")
    if not isinstance(records, dict) or not isinstance(problems, list):
        raise ValueError("Invalid snapshot structure")
    statuses: Counter[str] = Counter()
    for record in records.values():
        if not isinstance(record, dict):
            statuses["invalid_record"] += 1
            continue
        status = record.get("status")
        statuses[status if isinstance(status, str) else "invalid_status"] += 1
    errors: Counter[str] = Counter()
    for problem in problems:
        if not isinstance(problem, dict):
            errors["invalid_problem"] += 1
            continue
        error = problem.get("error")
        errors[error if isinstance(error, str) else "unknown"] += 1
    return {
        "entries": len(records),
        "collected": statuses["collected"],
        "inaccessible": statuses["permission_denied"],
        "oversized": statuses["oversized"],
        "changed_during_scan": statuses["changed_during_scan"],
        "other_statuses": sum(value for key, value in statuses.items()
                              if key not in {"collected", "permission_denied", "oversized", "changed_during_scan"}),
        "walk_errors": len(problems),
        "walk_error_kinds": dict(sorted(errors.items())),
        "truncated": bool(snapshot.get("truncated", False)),
        "complete": snapshot.get("complete") is True,
    }


def format_coverage(label: str, snapshot: dict[str, Any]) -> str:
    """Return a stable copy/paste diagnostic with aggregate counts only."""
    if label not in {"before", "after"}:
        raise ValueError("Unexpected snapshot label")
    stats = summarize_coverage(snapshot)
    keys = ("entries", "collected", "inaccessible", "oversized",
            "changed_during_scan", "other_statuses", "walk_errors", "truncated")
    details = " ".join(f"{key}={stats[key]}" for key in keys)
    causes = ",".join(f"{key}:{value}" for key, value in stats["walk_error_kinds"].items()) or "none"
    return f"SG02_COVERAGE_{label.upper()} {details} walk_error_kinds={causes}"
