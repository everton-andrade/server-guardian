"""Rich audit presentation without attestation claims."""
from __future__ import annotations

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from ..models.audit_overview import AuditOverview


def print_audit_overview(value: AuditOverview, console: Console) -> None:
    console.print(Panel("NOT HOMOLOGATED — INPUT DATA UNAUTHENTICATED", title="Audit assurance"))
    table = Table(title="Server Guardian — consolidated audit overview")
    table.add_column("Area")
    table.add_column("Reported state", overflow="fold")
    for name, status in (("SG02 inventory", value.inventory),
                         ("SG07 / Lynis", value.lynis),
                         ("SG00 / SG02 verification claims", value.verification),
                         ("Execution and rollback claims", value.operation)):
        table.add_row(name, status)
    console.print(table)
    for blocker in value.blockers:
        console.print("BLOCKED: " + blocker, markup=False, highlight=False)
    console.print("E2E_HOMOLOGATION=BLOCKED (no independent validation performed)")
