"""License status visualization, not a licensing decision."""
from __future__ import annotations

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from ..models.license import LicenseSummary


def print_license(data: LicenseSummary, console: Console) -> None:
    table = Table(title="License status (display only)")
    table.add_column("Field")
    table.add_column("Value")
    table.add_row("Source", "SIMULATED" if data.source == "simulated"
                  else "AUTHENTICITY NOT VERIFIED")
    table.add_row("Product", data.product)
    table.add_row("Reported status", data.status.upper())
    table.add_row("Reported expiration", data.expires_at or "Not available")
    console.print(Panel(table, title="Server Guardian — Licensing"))
    console.print("This screen does not verify, activate or authorize any license.")
