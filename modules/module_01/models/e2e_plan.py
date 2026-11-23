"""Non-executing end-to-end readiness plan with fail-closed criteria."""
from __future__ import annotations
from dataclasses import dataclass
from ..adapters.evidence_status import EvidenceStatus

@dataclass(frozen=True)
class E2EStep:
    name: str
    state: str
    evidence_needed: str

REQUIRED = (
    ("Server inventory", "Validated SG02 inventory and independently verified evidence"),
    ("Initial Lynis baseline", "Signed SG07 baseline with independent verification"),
    ("Authorization", "SG00 authorization verified for exact operation"),
    ("Controlled execution", "SG00 execution receipt and postcondition"),
    ("Rollback", "Successful rollback test and signed receipt"),
    ("Final Lynis baseline", "New signed SG07 baseline for same target"),
    ("Comparison", "Bound before/after evidence and control outcomes"),
    ("Customer report", "Verified SG02 customer report and evidence chain"),
    ("License gate", "SG08 authoritative license decision"),
)

def build_e2e_plan(status: EvidenceStatus | None) -> tuple[E2EStep, ...]:
    """Never infer E2E completion from user-supplied JSON status claims."""
    steps = [E2EStep(name, "NOT VERIFIED", detail) for name, detail in REQUIRED]
    if status is not None:
        steps.append(E2EStep("External declarations", "UNAUTHENTICATED",
                             "Claims received from " + status.source_module
                             + "; no signature or provenance verification"))
    steps.append(E2EStep("E2E homologation", "BLOCKED",
                         "A separate authorized execution and verification is required"))
    return tuple(steps)
