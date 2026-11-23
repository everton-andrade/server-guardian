"""Public SG02 inventory and provisional SG07 summary: read-only file adapters.

This adapter never contacts the agent and does not authenticate files.
"""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
from ..models.inventory import Inventory
from ..adapters.inventory_json import load_inventory
from ..adapters.sg07_analysis import SG07Analysis, load_sg07_analysis

@dataclass(frozen=True)
class NativeInputs:
    inventory: Inventory | None
    analysis: SG07Analysis | None

class NativeSources:
    """Load only explicit, pre-existing JSON artifacts."""

    def load(self, sg02_path: Path | None, sg07_path: Path | None) -> NativeInputs:
        inventory = load_inventory(sg02_path) if sg02_path is not None else None
        analysis = load_sg07_analysis(sg07_path) if sg07_path is not None else None
        return NativeInputs(inventory, analysis)
