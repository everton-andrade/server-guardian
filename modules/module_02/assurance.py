"""Conservative, privacy-preserving assurance for two read-only snapshots."""

from __future__ import annotations

from typing import Any

from .comparison import compare_manifests
from .coverage_diagnostics import summarize_coverage


def build_assurance(before: dict[str, Any], after: dict[str, Any]) -> dict[str, Any]:
    """Report observed changes and uncertainty without assigning causality."""
    comparison = compare_manifests(before, after)
    first = summarize_coverage(before)
    second = summarize_coverage(after)
    counts = comparison["counts"]
    unverified = (
        counts["indeterminate"]
        + first["walk_errors"]
        + second["walk_errors"]
    )
    incomplete = not comparison["complete"]
    changed = sum(counts[name] for name in ("created", "removed", "modified"))
    status = "PARTIAL" if incomplete else "DRIFT" if changed else "PASS"
    return {
        "schema_version": "1.0",
        "status": status,
        "root": comparison["root"],
        "before_at": comparison["before_at"],
        "after_at": comparison["after_at"],
        "unchanged_observed": counts["unchanged"],
        "created_observed": counts["created"],
        "removed_observed": counts["removed"],
        "modified_observed": counts["modified"],
        "indeterminate_entries": counts["indeterminate"],
        "unreadable_before": first["inaccessible"],
        "unreadable_after": second["inaccessible"],
        "unreadable_directories_before": first["walk_errors"],
        "unreadable_directories_after": second["walk_errors"],
        "unverified_indicators": unverified,
        "coverage_complete": not incomplete,
        "note": (
            "File states are compared only at collection times. "
            "Unvisited directory contents have unknown size. "
            "Attribution and continuous integrity require independent audit evidence."
        ),
    }


def format_assurance(report: dict[str, Any]) -> str:
    """Emit a compact, copyable line with no sensitive file paths."""
    keys = ("unchanged_observed", "created_observed", "removed_observed",
            "modified_observed", "indeterminate_entries", "unreadable_before",
            "unreadable_after", "unreadable_directories_before",
            "unreadable_directories_after")
    if report.get("status") not in {"PASS", "PARTIAL", "DRIFT"}:
        raise ValueError("Invalid assurance status")
    if any(not isinstance(report.get(key), int) or report[key] < 0 for key in keys):
        raise ValueError("Invalid assurance counters")
    values = " ".join(f"{key}={report[key]}" for key in keys)
    return f"SG02_ASSURANCE={report['status']} {values}"
