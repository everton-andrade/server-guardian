"""Build an explicitly non-attested overview from presentation models."""
from __future__ import annotations

from dataclasses import dataclass

from ..adapters.evidence_status import EvidenceStatus
from ..adapters.sg07_analysis import SG07Analysis
from ..adapters.verification_result import VerificationResult
from .inventory import Inventory


@dataclass(frozen=True)
class AuditOverview:
    inventory: str
    lynis: str
    verification: str
    operation: str
    blockers: tuple[str, ...]


def build_audit_overview(
    inventory: Inventory,
    analysis: SG07Analysis | None,
    verification: VerificationResult | None,
    evidence: EvidenceStatus | None,
) -> AuditOverview:
    """Never infer a completed audit from an unsigned display JSON."""
    collected = sum(item.status == "collected" for item in inventory.observations.values())
    inventory_info = f"{collected}/5 collected; {inventory.origin}; NOT AUTHENTICATED"
    lynis = ("Unavailable — no SG07 analysis supplied" if analysis is None else
             f"Index {analysis.snapshot.hardening_index if analysis.snapshot.hardening_index is not None else 'N/A'}; "
             f"archive claim {analysis.archive_integrity_claim}; NOT AUTHENTICATED")
    verification_info = ("Unavailable" if verification is None else
                         f"{verification.module} declares {verification.verdict}; "
                         "NOT INDEPENDENTLY VERIFIED")
    operation = ("Unavailable" if evidence is None else
                 f"{evidence.source_module} declares authorization={evidence.authorization_claim}, "
                 f"rollback={evidence.rollback_claim}; NOT AUTHENTICATED")
    blockers = ["No independently verified signed evidence chain",
                "No proven authorized execution and rollback",
                "No bound before/after baselines and license gate"]
    if analysis is None:
        blockers.append("No SG07 analysis")
    if verification is None:
        blockers.append("No external verification summary")
    return AuditOverview(inventory_info, lynis, verification_info, operation,
                         tuple(blockers))
