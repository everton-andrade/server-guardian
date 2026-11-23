"""Unverified Lynis results display."""
from __future__ import annotations
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from ..models.lynis import LynisSnapshot

def print_lynis(data: LynisSnapshot, console: Console) -> None:
    table = Table.grid(padding=(0, 2))
    table.add_column(style="bold")
    table.add_column()
    table.add_row("Source", data.origin)
    table.add_row("Hardening Index", "Not available" if data.index is None else f"{data.index}/100 (reported)")
    table.add_row("Lynis version", data.version or "Not available")
    table.add_row("Warnings", "Not available" if data.warnings is None else str(data.warnings))
    table.add_row("Suggestions", "Not available" if data.suggestions is None else str(data.suggestions))
    console.print(Panel("SIMULATED — NOT AUDITED" if data.origin == "simulated" else
                        "EXTERNAL DATA — NOT AUTHENTICATED", title="Evidence status"))
    console.print(Panel(table, title="Lynis / SG07 presentation"))
