"""Read-only presentation of before/after snapshots."""
from __future__ import annotations

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from ..models.comparison import Comparison


def print_comparison(result: Comparison, console: Console) -> None:
    console.print(Panel(
        "SIMULATED COMPARISON — NOT AN AUDIT RESULT" if (
            result.before.source == result.after.source == "simulated"
        ) else "EXTERNAL COMPARISON — AUTHENTICITY NOT VERIFIED",
        title="Evidence status", style="yellow",
    ))
    summary = Table(title="Hardening Index (reported, not verified)")
    summary.add_column("Before")
    summary.add_column("After")
    summary.add_column("Delta")
    before = result.before.index
    after = result.after.index
    summary.add_row(
        "Unavailable" if before is None else str(before),
        "Unavailable" if after is None else str(after),
        "Inconclusive" if result.index_delta is None else f"{result.index_delta:+d}",
    )
    console.print(summary)
    table = Table(title="Control state changes")
    for title in ("Control", "Before", "After", "Assessment"):
        table.add_column(title)
    for change in result.changes:
        table.add_row(change.control_id, change.before, change.after, change.assessment)
    if not result.changes:
        table.add_row("—", "not_assessed", "not_assessed", "inconclusive")
    console.print(table)
