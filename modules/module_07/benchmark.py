"""Evidence-preserving Lynis benchmark comparison for the same server."""
from __future__ import annotations

from collections import Counter
from typing import Any, Mapping
from uuid import UUID


class BenchmarkError(ValueError):
    """Comparison cannot safely establish a valid reference."""


def _identity(value: Mapping[str, Any]) -> str:
    candidate = value.get("server_id")
    if not isinstance(candidate, str):
        raise BenchmarkError("server_id_missing")
    try:
        return str(UUID(candidate))
    except ValueError as exc:
        raise BenchmarkError("server_id_invalid") from exc


def _findings(value: Mapping[str, Any], field: str) -> Counter[str]:
    findings = value.get("lynis")
    if not isinstance(findings, dict):
        raise BenchmarkError("lynis_section_missing")
    raw = findings.get(field, [])
    if not isinstance(raw, list) or any(not isinstance(x, str) for x in raw):
        raise BenchmarkError(f"invalid_{field}")
    return Counter(raw)


def _difference(old: Counter[str], new: Counter[str]) -> list[str]:
    """Retain duplicates: two identical findings are still two findings."""
    return sorted((new - old).elements())


def _index(value: Mapping[str, Any]) -> int | None:
    lynis = value.get("lynis")
    if not isinstance(lynis, dict):
        raise BenchmarkError("lynis_section_missing")
    index = lynis.get("hardening_index")
    if index is None:
        return None
    if type(index) is not int or not 0 <= index <= 100:
        raise BenchmarkError("invalid_hardening_index")
    return index


def _test_set(value: Mapping[str, Any], field: str) -> set[str]:
    lynis = value["lynis"]
    raw = lynis.get(field, [])
    if not isinstance(raw, list) or any(not isinstance(x, str) for x in raw):
        raise BenchmarkError(f"invalid_{field}")
    return set(raw)


def compare_audits(
    before: Mapping[str, Any], after: Mapping[str, Any]
) -> dict[str, Any]:
    """Compare independent findings, without overriding the Lynis index.

    Skipped/executed tests are coverage indicators, not passed/failed tests.
    """
    server_id = _identity(before)
    if _identity(after) != server_id:
        raise BenchmarkError("cross_server_comparison_denied")
    old_idx, new_idx = _index(before), _index(after)
    old_warn = _findings(before, "warnings")
    new_warn = _findings(after, "warnings")
    old_suggest = _findings(before, "suggestions")
    new_suggest = _findings(after, "suggestions")
    before_executed = _test_set(before, "tests_executed")
    after_executed = _test_set(after, "tests_executed")
    before_skipped = _test_set(before, "tests_skipped")
    after_skipped = _test_set(after, "tests_skipped")
    new_warnings = _difference(old_warn, new_warn)
    resolved_warnings = _difference(new_warn, old_warn)
    new_suggestions = _difference(old_suggest, new_suggest)
    resolved_suggestions = _difference(new_suggest, old_suggest)
    lost_coverage = sorted(before_executed - after_executed)
    new_skipped = sorted(after_skipped - before_skipped)
    regressions = bool(new_warnings or lost_coverage or new_skipped)
    return {
        "schema_version": "sg07-benchmark-2",
        "server_id": server_id,
        "hardening_index_before": old_idx,
        "hardening_index_after": new_idx,
        "hardening_index_delta": (
            new_idx - old_idx if old_idx is not None and new_idx is not None
            else None
        ),
        "new_warnings": new_warnings,
        "resolved_warnings": resolved_warnings,
        "new_suggestions": new_suggestions,
        "resolved_suggestions": resolved_suggestions,
        "newly_executed_tests": sorted(after_executed - before_executed),
        "no_longer_executed_tests": lost_coverage,
        "newly_skipped_tests": new_skipped,
        "regression_status": "DETECTED" if regressions else "NOT_DETECTED",
        "regression_basis": "warnings_and_test_coverage_only",
        "limitations": [
            "No control PASS/FAIL status inferred from Lynis tests_executed.",
            "Changed applicability and Lynis versions may affect comparability.",
            "NOT_DETECTED does not prove absence of security regressions.",
        ],
    }
