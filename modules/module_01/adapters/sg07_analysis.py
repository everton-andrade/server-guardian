"""Provisional reader for SG07 *analysis summaries*, not an SG07 public API.

Never interprets an archive-integrity assertion as signature verification.
"""
from __future__ import annotations

import json
import os
import stat
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ..models.lynis import LynisSnapshot

MAX_BYTES = 64 * 1024


class SG07AnalysisError(ValueError):
    """Untrusted SG07 analysis summary cannot be displayed."""


def _unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    data: dict[str, Any] = {}
    for key, value in pairs:
        if key in data:
            raise SG07AnalysisError("Duplicate JSON field")
        data[key] = value
    return data


def _constant(_value: str) -> None:
    raise SG07AnalysisError("Invalid JSON number")


def _read(path: Path) -> Any:
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    try:
        fd = os.open(path, flags)
        try:
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                raise SG07AnalysisError("Not a regular file")
            if os.fstat(fd).st_size > MAX_BYTES:
                raise SG07AnalysisError("SG07 summary too large")
            with os.fdopen(os.dup(fd), "rb") as stream:
                raw = stream.read(MAX_BYTES + 1)
        finally:
            os.close(fd)
        if len(raw) > MAX_BYTES:
            raise SG07AnalysisError("SG07 summary too large")
        return json.loads(raw.decode("utf-8"), object_pairs_hook=_unique,
                          parse_constant=_constant)
    except (OSError, UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        raise SG07AnalysisError("Cannot read SG07 analysis JSON") from exc


@dataclass(frozen=True)
class SG07Analysis:
    """Displayed fields and unverified declarations from an external summary."""

    snapshot: LynisSnapshot
    archive_integrity_claim: str
    source: str


def _count(value: Any, name: str) -> int | None:
    if value is None:
        return None
    if type(value) is not int or not 0 <= value <= 100000:
        raise SG07AnalysisError("Invalid " + name)
    return value


def _text(value: Any, label: str) -> str | None:
    if value is None:
        return None
    if (not isinstance(value, str) or not 1 <= len(value) <= 40
            or not value.isprintable() or any(ord(ch) == 127 for ch in value)):
        raise SG07AnalysisError("Invalid " + label)
    return value


def parse_sg07_analysis(payload: Any, *, simulated: bool) -> SG07Analysis:
    """Accept a narrow observed summary shape; no signature verification."""
    if not isinstance(payload, dict) or not {"archive_integrity", "observations"} <= payload.keys():
        raise SG07AnalysisError("Not an SG07 analysis summary")
    if len(payload) > 12:
        raise SG07AnalysisError("Unexpected SG07 summary size")
    claim = payload["archive_integrity"]
    if claim not in ("PASS", "FAIL", "INCONCLUSIVE"):
        raise SG07AnalysisError("Invalid integrity declaration")
    observations = payload["observations"]
    if not isinstance(observations, dict) or len(observations) > 40:
        raise SG07AnalysisError("Invalid observations")
    index = observations.get("hardening_index")
    if index is not None and (type(index) is not int or not 0 <= index <= 100):
        raise SG07AnalysisError("Invalid Hardening Index")
    warnings = _count(observations.get("warnings"), "warnings")
    suggestions = _count(observations.get("suggestions"), "suggestions")
    version = _text(observations.get("lynis_version"), "Lynis version")
    if claim != "PASS":
        index = None  # A failed archive integrity claim must not show a trusted index.
    origin = "simulated" if simulated else "external_unverified"
    snapshot = LynisSnapshot(index, "reported" if index is not None else "unavailable",
                             version, warnings, suggestions, origin)
    return SG07Analysis(snapshot, claim, origin)


def load_sg07_analysis(path: Path, *, simulated: bool = False) -> SG07Analysis:
    return parse_sg07_analysis(_read(path), simulated=simulated)
