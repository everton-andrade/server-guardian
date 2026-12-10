"""Rich rendering of imported SG02/SG07 presentation contracts."""
from __future__ import annotations

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from ..models.source_contract import SourceContract


def print_source_contract(contract: SourceContract, console: Console) -> None:
    console.print(Panel("EXTERNAL DATA — NOT AUTHENTICATED", title="Evidence status"))
    table = Table(title="Versioned SG01 presentation contract")
    table.add_column("Property")
    table.add_column("Reported value")
    table.add_row("SG01 contract", contract.schema_version)
    table.add_row("SG02 schema", "0.1")
    table.add_row("SG02 observations", str(sum(
        item.status == "collected" for item in contract.inventory.observations.values()
    )) + "/5 collected (reported)")
    table.add_row("SG02 origin", contract.inventory.origin)
    if contract.analysis is None:
        table.add_row("SG07 analysis", "Not supplied")
        table.add_row("Hardening Index", "Not available")
    else:
        index = contract.analysis.snapshot.index
        table.add_row("SG07 analysis", "Imported (provisional)")
        table.add_row("Hardening Index", str(index) if index is not None else "Not available")
        table.add_row("SG07 integrity claim", contract.analysis.archive_integrity_claim)
    table.add_row("Signature verification", "NOT PERFORMED")
    table.add_row("E2E homologation", contract.readiness)
    console.print(table)
    console.print("SG01_SOURCE_CONTRACT=PASS (parse/presentation only)")
    console.print("E2E_HOMOLOGATION=BLOCKED (no independent verification)")
