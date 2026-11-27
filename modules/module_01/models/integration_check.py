"""Explicit readiness gates for a *future* privileged end-to-end test."""
from __future__ import annotations
from dataclasses import dataclass
from .inventory import Inventory
from .inventory_assurance import summarize_inventory
from ..adapters.sg07_analysis import SG07Analysis


@dataclass(frozen=True)
class IntegrationGate:
    name: str
    state: str
    explanation: str


def assess_readiness(inventory: Inventory, analysis: SG07Analysis | None) -> tuple[IntegrationGate, ...]:
    summary = summarize_inventory(inventory)
    inventory_ready = summary.complete and inventory.origin != "simulated" and inventory.supported_target
    analysis_ready = (analysis is not None and analysis.source != "simulated"
                      and analysis.archive_integrity_claim == "PASS"
                      and analysis.snapshot.index is not None)
    return (
        IntegrationGate("SG02 inventory (reported)", "REPORTED" if inventory_ready else "BLOCKED",
                        "External collection present; no signature verification" if inventory_ready
                        else "Real supported-target inventory with 5 observations required"),
        IntegrationGate("SG07 analysis (reported)", "REPORTED" if analysis_ready else "BLOCKED",
                        "External summary present; integrity declaration unverified" if analysis_ready
                        else "SG07 summary with declared PASS and index required"),
        IntegrationGate("SG00 authorization", "NOT TESTED", "No controller operation invoked"),
        IntegrationGate("Hardening & rollback", "NOT TESTED", "No change or rollback invoked"),
        IntegrationGate("Evidence signatures", "NOT VERIFIED", "Independent verifier not integrated"),
        IntegrationGate("E2E homologation", "BLOCKED", "Read-only display is not E2E homologation"),
    )
