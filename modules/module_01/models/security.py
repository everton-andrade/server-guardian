"""Presentation-only schema for risk findings and an optional Lynis index."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


class SecurityDataError(ValueError):
    """Malformed or unsupported security presentation data."""


def _object(value: Any, keys: set[str], label: str) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value) != keys:
        raise SecurityDataError(f"Invalid fields in {label}")
    return value


def _text(value: Any, label: str, limit: int = 160) -> str:
    if (not isinstance(value, str) or not 1 <= len(value) <= limit
            or any(ord(c) < 32 or ord(c) == 127 for c in value)):
        raise SecurityDataError(f"Invalid text in {label}")
    return value


@dataclass(frozen=True)
class Finding:
    control_id: str
    severity: str
    status: str
    summary: str

    @classmethod
    def parse(cls, value: Any) -> Finding:
        data = _object(value, {"control_id", "severity", "status", "summary"}, "finding")
        control = _text(data["control_id"], "control_id", 64)
        level = _text(data["severity"], "severity")
        status = _text(data["status"], "status")
        if level not in {"critical", "high", "medium", "low"}:
            raise SecurityDataError("Unknown severity")
        if status not in {"open", "resolved", "inconclusive"}:
            raise SecurityDataError("Unknown finding status")
        return cls(control, level, status, _text(data["summary"], "summary"))


@dataclass(frozen=True)
class SecuritySnapshot:
    source: str
    index: int | None
    index_status: str
    findings: tuple[Finding, ...]

    @classmethod
    def parse(cls, value: Any, *, simulated: bool) -> SecuritySnapshot:
        data = _object(value, {"schema_version", "source", "hardening_index", "findings"}, "root")
        if data["schema_version"] != "sg01.security.v1":
            raise SecurityDataError("Unsupported security schema")
        source = _text(data["source"], "source")
        if source not in {"simulated", "external_unverified"}:
            raise SecurityDataError("Unsupported source")
        if simulated != (source == "simulated"):
            raise SecurityDataError("Source does not match file origin")
        index = _object(data["hardening_index"], {"value", "status"}, "hardening_index")
        index_status = _text(index["status"], "index.status")
        if index_status not in {"unavailable", "reported"}:
            raise SecurityDataError("Unsupported index status")
        number = index["value"]
        if index_status == "unavailable" and number is not None:
            raise SecurityDataError("Unavailable index must be null")
        if index_status == "reported" and (type(number) is not int or not 0 <= number <= 100):
            raise SecurityDataError("Reported index must be an integer from 0 to 100")
        raw = data["findings"]
        if not isinstance(raw, list) or len(raw) > 500:
            raise SecurityDataError("Invalid findings list")
        findings = tuple(Finding.parse(item) for item in raw)
        ids = [item.control_id for item in findings]
        if len(ids) != len(set(ids)):
            raise SecurityDataError("Duplicate control_id")
        return cls(source, number, index_status, findings)

    def counts(self) -> dict[str, int]:
        """Only open findings contribute to actionable risk indicators."""
        levels = ("critical", "high", "medium", "low")
        return {level: sum(f.severity == level and f.status == "open" for f in self.findings) for level in levels}
