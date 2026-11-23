"""Strict, read-only interpretation of an original Lynis report.dat payload.

This parser never rewrites evidence or infers that unreported tests passed.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

MAX_REPORT_BYTES = 32 * 1024 * 1024
KEY_PATTERN = re.compile(r"[A-Za-z0-9_]+(?:\[\])?\Z")
TEST_ID_PATTERN = re.compile(r"[A-Za-z][A-Za-z0-9_-]{1,79}\Z")


class LynisParseError(ValueError):
    """Original Lynis data cannot be safely interpreted."""


@dataclass(frozen=True)
class LynisReport:
    """Normalized findings alongside all original, ordered key/value entries."""

    version: str | None
    hardening_index: int | None
    warnings: tuple[str, ...]
    suggestions: tuple[str, ...]
    tests_executed: tuple[str, ...]
    tests_skipped: tuple[str, ...]
    entries: tuple[tuple[str, str], ...]
    problems: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        """Produce a JSON-serializable representation without score adjustment."""
        return {
            "lynis_version": self.version,
            "hardening_index": self.hardening_index,
            "warnings": list(self.warnings),
            "suggestions": list(self.suggestions),
            "tests_executed": list(self.tests_executed),
            "tests_skipped": list(self.tests_skipped),
            "entries": [[key, value] for key, value in self.entries],
            "problems": list(self.problems),
            "coverage": "INCOMPLETE" if self.problems else "PARTIAL",
        }


def _records(payload: bytes) -> tuple[tuple[str, str], ...]:
    if len(payload) > MAX_REPORT_BYTES:
        raise LynisParseError("report_too_large")
    try:
        text = payload.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise LynisParseError("report_invalid_utf8") from exc
    if "\x00" in text:
        raise LynisParseError("report_contains_nul")
    records: list[tuple[str, str]] = []
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if "=" not in line:
            continue  # Preserve unrecognized lines in the original evidence.
        key, value = line.split("=", 1)
        if KEY_PATTERN.fullmatch(key):
            records.append((key, value))
    return tuple(records)


def _unique_scalar(entries: tuple[tuple[str, str], ...], key: str) -> str | None:
    matches = [value for field, value in entries if field == key]
    return matches[0] if len(matches) == 1 and matches[0] else None


def _ordered_values(entries: tuple[tuple[str, str], ...], key: str) -> tuple[str, ...]:
    return tuple(
        value for field, value in entries if field in (key, f"{key}[]")
    )


def _tests(entries: tuple[tuple[str, str], ...], field: str) -> tuple[str, ...]:
    """Tokenize declared identifiers, never treating execution as a PASS."""
    found: list[str] = []
    for item in _ordered_values(entries, field):
        for token in re.split(r"[|,\s]+", item):
            if token and TEST_ID_PATTERN.fullmatch(token) and token not in found:
                found.append(token)
    return tuple(found)


def parse_report(payload: bytes) -> LynisReport:
    """Read Lynis records with duplicate-score and unknown-state safeguards."""
    entries = _records(payload)
    problems: list[str] = []
    index_text = _unique_scalar(entries, "hardening_index")
    version = _unique_scalar(entries, "lynis_version")
    index: int | None = None
    if index_text is not None and re.fullmatch(r"[0-9]{1,3}", index_text):
        number = int(index_text)
        if number <= 100:
            index = number
    if index is None:
        problems.append("hardening_index_missing_or_invalid")
    if version is None:
        problems.append("lynis_version_missing_or_ambiguous")
    if not entries:
        problems.append("no_report_records")
    return LynisReport(
        version=version,
        hardening_index=index,
        warnings=_ordered_values(entries, "warning"),
        suggestions=_ordered_values(entries, "suggestion"),
        tests_executed=_tests(entries, "tests_executed"),
        tests_skipped=_tests(entries, "tests_skipped"),
        entries=entries,
        problems=tuple(problems),
    )
