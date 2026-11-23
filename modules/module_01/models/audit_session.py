"""Immutable presentation of a pair of independent, unverified source files."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from ..adapters.inventory_json import load_inventory
from ..adapters.sg07_analysis import load_sg07_analysis
from .inventory import Inventory
from ..adapters.sg07_analysis import SG07Analysis


@dataclass(frozen=True)
class AuditSession:
    inventory: Inventory
    analysis: SG07Analysis
    inventory_path: Path
    analysis_path: Path

    @property
    def observed_count(self) -> int:
        return sum(observation.status == "collected"
                   for observation in self.inventory.observations.values())

    @property
    def completeness(self) -> str:
        if not self.inventory.supported_target:
            return "UNSUPPORTED"
        if self.observed_count != len(self.inventory.observations):
            return "INCOMPLETE"
        if self.analysis.snapshot.index is None:
            return "INCOMPLETE"
        return "REPORTED_COMPLETE"

    @property
    def homologation(self) -> str:
        return "BLOCKED"


class AuditSessionService:
    """Load display data only; no collection, SSH or signature checking."""

    def load(self, inventory_path: Path, analysis_path: Path) -> AuditSession:
        inventory = load_inventory(inventory_path)
        analysis = load_sg07_analysis(analysis_path)
        return AuditSession(inventory, analysis, inventory_path, analysis_path)
