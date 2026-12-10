"""Immutable local read-only E2E input assessment. Never an attestation."""
from __future__ import annotations
from dataclasses import dataclass
from .inventory import Inventory
from ..adapters.sg07_analysis import SG07Analysis

@dataclass(frozen=True)
class ReadinessReport:
    sg02_supplied: bool
    sg02_complete: bool
    sg07_supplied: bool
    sg07_has_index: bool
    blockers: tuple[str, ...]

    @property
    def ready(self) -> bool:
        # No signed evidence chain / authorization / rollback checked by SG01.
        return False

class ReadinessService:
    """Assess availability and reported completeness of imported records."""

    def assess(self, inventory: Inventory | None, analysis: SG07Analysis | None) -> ReadinessReport:
        complete = (inventory is not None and inventory.supported_target and
                    all(obs.status == 'collected' for obs in inventory.observations.values()))
        indexed = analysis is not None and analysis.snapshot.index is not None
        blockers = []
        if inventory is None:
            blockers.append('SG02 inventory JSON not supplied')
        elif not complete:
            blockers.append('SG02 inventory incomplete or unsupported target')
        if analysis is None:
            blockers.append('SG07 analysis JSON not supplied')
        elif not indexed:
            blockers.append('SG07 Hardening Index unavailable or declared integrity failed')
        blockers.extend((
            'Independent signed evidence-chain verification not performed',
            'Authorized execution and rollback not proven',
            'Before/after baseline binding and license gate not proven',
        ))
        return ReadinessReport(inventory is not None, bool(complete),
                               analysis is not None, bool(indexed), tuple(blockers))
