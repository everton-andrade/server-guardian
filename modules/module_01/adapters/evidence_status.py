"""Display-only view of external verification results; never verifies signatures."""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from .sg07_analysis import _read, SG07AnalysisError

class EvidenceStatusError(ValueError):
    """Invalid or unsafe external status summary."""

@dataclass(frozen=True)
class EvidenceStatus:
    source_module: str
    execution_id: str
    signature_claim: str
    authorization_claim: str
    rollback_claim: str
    source: str = "external_unverified"

_ALLOWED = {"PASS", "FAIL", "NOT_TESTED", "INCONCLUSIVE"}

def parse_evidence_status(data: Any, *, simulated: bool = False) -> EvidenceStatus:
    """Parse a *claim* produced elsewhere; no truth elevation is possible."""
    if not isinstance(data, dict) or set(data) != {
        "schema_version", "source_module", "execution_id", "signature_status",
        "authorization_status", "rollback_status",
    }:
        raise EvidenceStatusError("Unexpected evidence status schema")
    if data["schema_version"] != "sg01-display-1":
        raise EvidenceStatusError("Unsupported schema")
    module = data["source_module"]
    if type(module) is not str or module not in {"SG00", "SG02", "SG07"}:
        raise EvidenceStatusError("Invalid source module")
    execution = data["execution_id"]
    if (type(execution) is not str or not 1 <= len(execution) <= 80
            or not all(c.isascii() and (c.isalnum() or c in "-_.") for c in execution)):
        raise EvidenceStatusError("Invalid execution id")
    values = [data[key] for key in (
        "signature_status", "authorization_status", "rollback_status")]
    if any(type(value) is not str or value not in _ALLOWED for value in values):
        raise EvidenceStatusError("Invalid verification declaration")
    return EvidenceStatus(module, execution, *values,
                          "simulated" if simulated else "external_unverified")

def load_evidence_status(path: Path, *, simulated: bool = False) -> EvidenceStatus:
    try:
        return parse_evidence_status(_read(path), simulated=simulated)
    except SG07AnalysisError as exc:
        raise EvidenceStatusError("Cannot read evidence status JSON") from exc
