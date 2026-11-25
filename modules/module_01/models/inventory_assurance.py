"""Read-only SG02 inventory coverage summary; not an authenticity assertion."""
from __future__ import annotations

from dataclasses import dataclass

from .inventory import Inventory, OBSERVATIONS


@dataclass(frozen=True)
class InventoryAssurance:
    source: str
    collected: int
    incomplete: int
    supported_target_reported: bool
    complete: bool
    status: str


def summarize_inventory(inventory: Inventory) -> InventoryAssurance:
    """Describe collection completeness without claiming evidence verification."""
    collected = sum(
        inventory.observations[name].status == "collected"
        for name in OBSERVATIONS
    )
    incomplete = len(OBSERVATIONS) - collected
    status = "REPORTED COMPLETE" if incomplete == 0 else "INCOMPLETE"
    return InventoryAssurance(
        source=inventory.origin,
        collected=collected,
        incomplete=incomplete,
        supported_target_reported=inventory.supported_target,
        complete=incomplete == 0,
        status=status,
    )
