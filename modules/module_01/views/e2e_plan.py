"""E2E approval gate presentation; always fail-closed until integrated verifier."""
from __future__ import annotations
from rich.console import Console
from rich.table import Table
from ..models.e2e_plan import E2EStep

def print_e2e_plan(steps: tuple[E2EStep, ...], console: Console) -> None:
    table = Table(title="Server Guardian — E2E homologation checklist")
    table.add_column("Gate")
    table.add_column("Status")
    table.add_column("Required proof")
    for step in steps:
        table.add_row(step.name, step.state, step.evidence_needed)
    console.print(table)
    console.print("SG01_E2E_PLAN=PASS (checklist generated; no operations performed)")
    console.print("E2E_HOMOLOGATION=BLOCKED (independent evidence verification required)")
