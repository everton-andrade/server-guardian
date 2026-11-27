"""Read-only SG02 + SG07 presentation smoke check."""
from __future__ import annotations
from rich.console import Console
from ..models.inventory import Inventory
from ..models.inventory_assurance import summarize_inventory
from ..models.lynis import LynisSnapshot
from .lynis import print_lynis

def print_e2e(inventory: Inventory, lynis: LynisSnapshot, console: Console) -> None:
    summary = summarize_inventory(inventory)
    console.print("SG01_READONLY_E2E=PASS (presentation only; NO live audit or authorization)")
    console.print(f"SG02 inventory collection: {summary.status} ({summary.collected}/5 collected)")
    console.print(f"Inventory source: {inventory.origin} — NOT AUTHENTICATED")
    print_lynis(lynis, console)
    console.print("NOT E2E HOMOLOGATED — signatures, execution and rollback NOT TESTED")
