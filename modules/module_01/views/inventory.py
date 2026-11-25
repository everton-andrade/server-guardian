"""Render SG02 observations without promoting collection into verification."""
from __future__ import annotations

from rich.console import Console, Group
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from ..models.inventory import Inventory, OBSERVATIONS


def inventory_view(data: Inventory) -> Group:
    title = ("SIMULATED INVENTORY — NOT AN AUDIT RESULT" if data.origin == "simulated"
             else "EXTERNAL INVENTORY — AUTHENTICITY NOT VERIFIED")
    info = Table.grid(padding=(0, 2))
    info.add_column(style="bold")
    info.add_column()
    info.add_row("Schema", "SG02 inventory 0.1")
    info.add_row("Collected at", Text(data.collected_at))
    info.add_row("Supported target (reported)", "Yes" if data.supported_target else "No")
    values = Table(title="Inventory observations", expand=True)
    values.add_column("Field")
    values.add_column("Value", overflow="fold")
    values.add_column("Collection status")
    for name in OBSERVATIONS:
        obs = data.observations[name]
        values.add_row(name.replace("_", " ").title(), Text(obs.value or "Not available"),
                       Text(obs.status.upper()))
    return Group(Panel(Text(title, style="bold yellow")), Panel(info, title="Source metadata"), values)


def print_inventory(data: Inventory, console: Console) -> None:
    console.print(inventory_view(data))
