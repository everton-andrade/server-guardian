"""Read-only SG07 analysis summary visualization."""
from __future__ import annotations
from rich.console import Console
from rich.panel import Panel
from ..adapters.sg07_analysis import SG07Analysis
from .lynis import print_lynis


def print_sg07_analysis(result: SG07Analysis, console: Console) -> None:
    console.print(Panel(
        f"Archive integrity declaration: {result.archive_integrity_claim} (UNVERIFIED)\n"
        "SG07 native schema not yet formally integrated; no signatures checked.",
        title="SG07 analysis import",
    ))
    print_lynis(result.snapshot, console)
