"""SG02 collection coverage presentation."""
from __future__ import annotations

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from ..models.inventory import Inventory
from ..models.inventory_assurance import summarize_inventory


def print_inventory_assurance(data: Inventory, console: Console) -> None:
    """Render reported collection coverage, never verification status."""
    summary = summarize_inventory(data)
    table = Table(title="SG02 Inventory Coverage (reported)")
    table.add_column("Metric")
    table.add_column("Value", overflow="fold")
    table.add_row("Collection status", summary.status)
    table.add_row("Collected observations", str(summary.collected))
    table.add_row("Incomplete observations", str(summary.incomplete))
    table.add_row("Supported target (reported)", "Yes" if summary.supported_target_reported else "No")
    table.add_row("Provenance", summary.source)
    console.print(Panel("NOT VERIFIED — JSON provenance is not a signature or authorization"))
    console.print(table)
    for name, observation in data.observations.items():
        if observation.status != "collected":
            console.print(f"{name}: {observation.status}", markup=False)
