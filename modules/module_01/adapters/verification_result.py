"""Read-only, bounded display adapter for third-party verification *claims*.

This file is NOT an SG00/SG02 official wire contract, nor a signature verifier.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .sg07_analysis import SG07AnalysisError, _read


class VerificationResultError(ValueError):
    """Unsupported or untrusted summary."""


_ALLOWED_VERDICTS = frozenset({"PASS", "FAIL", "INCONCLUSIVE", "NOT_TESTED"})
_ALLOWED_CHECKS = frozenset({"signature", "authorization", "execution", "rollback", "artifact_integrity"})
_ALLOWED_MODULES = frozenset({"SG00", "SG02"})


def _token(value: Any, label: str, maximum: int = 80) -> str:
    if (type(value) is not str or not 1 <= len(value) <= maximum
            or not all(char.isascii() and (char.isalnum() or char in "-_.")
                       for char in value)):
        raise VerificationResultError(f"Invalid {label}")
    return value


@dataclass(frozen=True)
class VerificationResult:
    module: str
    execution_id: str
    verifier: str
    verdict: str
    checks: tuple[tuple[str, str], ...]
    provenance: str = "external_unverified"


def parse_verification_result(payload: Any) -> VerificationResult:
    """Parse a display-only summary without promoting claims into evidence."""
    required = {"schema_version", "module", "execution_id", "verifier", "verdict", "checks"}
    if not isinstance(payload, dict) or set(payload) != required:
        raise VerificationResultError("Unexpected verification result schema")
    if payload["schema_version"] != "sg01-verification-display-1":
        raise VerificationResultError("Unsupported verification result version")
    module = payload["module"]
    if type(module) is not str or module not in _ALLOWED_MODULES:
        raise VerificationResultError("Invalid source module")
    execution_id = _token(payload["execution_id"], "execution id")
    verifier = _token(payload["verifier"], "verifier")
    verdict = payload["verdict"]
    if type(verdict) is not str or verdict not in _ALLOWED_VERDICTS:
        raise VerificationResultError("Invalid verdict")
    checks = payload["checks"]
    if not isinstance(checks, dict) or not checks or not set(checks) <= _ALLOWED_CHECKS:
        raise VerificationResultError("Invalid check names")
    if any(type(value) is not str or value not in _ALLOWED_VERDICTS
           for value in checks.values()):
        raise VerificationResultError("Invalid check outcome")
    if verdict == "PASS" and any(value != "PASS" for value in checks.values()):
        raise VerificationResultError("Contradictory verification declaration")
    return VerificationResult(module, execution_id, verifier, verdict,
                              tuple(sorted(checks.items())))


def load_verification_result(path: Path) -> VerificationResult:
    try:
        return parse_verification_result(_read(path))
    except SG07AnalysisError as exc:
        raise VerificationResultError("Cannot read verification result JSON") from exc
