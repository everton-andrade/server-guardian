"""Render integration gates without claiming real authorization."""
from __future__ import annotations
from rich.console import Console
from rich.table import Table
from ..models.integration_check import IntegrationGate


def print_integration_check(gates: tuple[IntegrationGate, ...], console: Console) -> None:
    table = Table(title="SG01 read-only integration readiness")
    table.add_column("Gate")
    table.add_column("State")
    table.add_column("Reason")
    for gate in gates:
        table.add_row(gate.name, gate.state, gate.explanation)
    console.print(table)
    console.print("SG01_INTEGRATION_CHECK=PASS (classification only)")
    console.print("E2E_HOMOLOGATION=BLOCKED (no execution, signatures or rollback tested)")
