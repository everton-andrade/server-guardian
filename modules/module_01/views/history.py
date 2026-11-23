"""Rich operation history renderer: no operation execution."""
from __future__ import annotations

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from ..models.history import History


def print_history(history: History, console: Console) -> None:
    label = ("SIMULATED OPERATION HISTORY — NO OPERATIONS EXECUTED" if
             history.source == "simulated" else
             "EXTERNAL OPERATION HISTORY — AUTHENTICITY NOT VERIFIED")
    console.print(Panel(label, title="Operation provenance", style="yellow"))
    table = Table(title="History and reported progress")
    for title in ("Operation", "Module", "State", "Progress", "Timestamp", "Description"):
        table.add_column(title)
    for item in history.operations:
        progress = "Unknown" if item.progress is None else f"{item.progress}%"
        table.add_row(item.operation_id, item.module, f"{item.state} (reported)",
                      progress, item.timestamp, item.description)
    if not history.operations:
        table.add_row("—", "—", "Not reported", "Unknown", "—", "No history available")
    console.print(table)
