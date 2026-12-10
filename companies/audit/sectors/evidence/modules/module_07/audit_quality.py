"""Conservative offline quality gate for Lynis audit comparisons.

No remote authorization or signature verification is performed here.
A comparison is descriptive; incomplete evidence cannot prove improvement.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Mapping
from uuid import UUID

from modules.module_07.benchmark import BenchmarkError, compare_audits


class AuditQualityError(ValueError):
    """Malformed inputs cannot be interpreted safely."""


def _server_id(audit: Mapping[str, Any]) -> str:
    value = audit.get("server_id")
    try:
        if not isinstance(value, str):
            raise ValueError("not a string")
        identifier = str(UUID(value))
        if identifier != value:
            raise ValueError("noncanonical UUID")
    except ValueError as exc:
        raise AuditQualityError("invalid_server_id") from exc
    return identifier


def _lynis(audit: Mapping[str, Any]) -> Mapping[str, Any]:
    value = audit.get("lynis")
    if not isinstance(value, dict):
        raise AuditQualityError("invalid_lynis_section")
    return value


def _time(audit: Mapping[str, Any]) -> datetime | None:
    value = audit.get("collected_at")
    if value is None:
        return None
    if not isinstance(value, str):
        raise AuditQualityError("invalid_collection_time")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise AuditQualityError("invalid_collection_time") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise AuditQualityError("collection_time_not_timezone_aware")
    return parsed.astimezone(timezone.utc)


def _problems(audit: Mapping[str, Any]) -> list[str]:
    lynis = _lynis(audit)
    raw = lynis.get("problems", [])
    if not isinstance(raw, list) or any(not isinstance(x, str) for x in raw):
        raise AuditQualityError("invalid_parser_problems")
    return raw


def _version(audit: Mapping[str, Any]) -> str | None:
    lynis = _lynis(audit)
    version = lynis.get("lynis_version", lynis.get("version"))
    if version is not None and (not isinstance(version, str) or not version.strip()):
        raise AuditQualityError("invalid_lynis_version")
    return version


def _execution_issues(audit: Mapping[str, Any], label: str) -> list[str]:
    issues: list[str] = []
    execution = audit.get("execution")
    if not isinstance(execution, dict):
        issues.append(f"{label}:execution_attestation_absent")
    else:
        if execution.get("authorized") is not True:
            issues.append(f"{label}:authorization_unverified")
        if execution.get("signed") is not True:
            issues.append(f"{label}:signature_unverified")
        if execution.get("status") not in ("completed", "success"):
            issues.append(f"{label}:execution_not_confirmed_complete")
    return issues


def _coverage_issues(audit: Mapping[str, Any], label: str) -> list[str]:
    issues = [f"{label}:parser:{problem}" for problem in _problems(audit)]
    coverage = audit.get("coverage")
    if isinstance(coverage, dict):
        if coverage.get("status") != "COMPLETE":
            issues.append(f"{label}:coverage_not_confirmed_complete")
        reasons = coverage.get("reasons", [])
        if not isinstance(reasons, list) or any(not isinstance(x, str) for x in reasons):
            raise AuditQualityError("invalid_coverage_reasons")
        issues.extend(f"{label}:coverage:{reason}" for reason in reasons)
    elif coverage != "COMPLETE":
        issues.append(f"{label}:coverage_not_confirmed_complete")
    return issues


def assess_comparison(
    before: Mapping[str, Any], after: Mapping[str, Any]
) -> dict[str, Any]:
    """Compare findings while separately reporting quality and authenticity gaps.

    `comparable` means sufficient for a *descriptive* finding delta, not a
    complete security assessment. No field asserts verified M00 authenticity.
    """
    before_id = _server_id(before)
    if _server_id(after) != before_id:
        raise AuditQualityError("cross_server_comparison_denied")
    before_time, after_time = _time(before), _time(after)
    try:
        comparison = compare_audits(before, after)
    except BenchmarkError as exc:
        raise AuditQualityError(str(exc)) from exc
    issues: list[str] = []
    if before_time is None or after_time is None:
        issues.append("collection_timestamp_missing")
    elif after_time <= before_time:
        issues.append("collection_chronology_invalid")
    before_version, after_version = _version(before), _version(after)
    if before_version is None or after_version is None:
        issues.append("lynis_version_unavailable")
    elif before_version != after_version:
        issues.append("lynis_version_changed")
    issues.extend(_coverage_issues(before, "before"))
    issues.extend(_coverage_issues(after, "after"))
    attestation_issues = _execution_issues(before, "before") + _execution_issues(after, "after")
    issues.extend(attestation_issues)
    reliable_delta = not any(
        reason in issues for reason in (
            "collection_timestamp_missing", "collection_chronology_invalid",
            "lynis_version_unavailable", "lynis_version_changed",
        )
    ) and not any(":parser:" in reason for reason in issues)
    complete = not issues
    return {
        "schema_version": "sg07-quality-comparison-1",
        "server_id": before_id,
        "comparison": comparison,
        "descriptive_comparison_available": reliable_delta,
        "quality_status": "SUFFICIENT" if complete else "INCONCLUSIVE",
        "authenticity": "NOT_VERIFIED_BY_THIS_COMPONENT",
        "issues": sorted(set(issues)),
        "interpretation": (
            "Descriptive differences only; incomplete audit coverage cannot "
            "establish absence of regressions. Verification of M00 signatures "
            "must occur independently."
        ),
    }
