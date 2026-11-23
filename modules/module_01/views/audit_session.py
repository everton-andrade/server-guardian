"""Render read-only imported SG02 / SG07 results with explicit trust boundary."""
from __future__ import annotations

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from ..models.audit_session import AuditSession


def print_audit_session(session: AuditSession, console: Console) -> None:
    console.print(Panel("EXTERNAL DATA — NOT AUTHENTICATED", title="Evidence provenance"))
    table = Table(title="SG02 + SG07 imported audit display")
    table.add_column("Metric")
    table.add_column("Reported value")
    for name, observation in session.inventory.observations.items():
        value = observation.value if observation.status == "collected" else observation.status
        table.add_row(name, value or "Not available")
    index = session.analysis.snapshot.index
    table.add_row("Hardening Index", str(index) if index is not None else "Not available")
    table.add_row("SG07 archive integrity claim", session.analysis.archive_integrity_claim)
    table.add_row("Completeness", session.completeness)
    table.add_row("Authentication", "NOT VERIFIED")
    table.add_row("E2E homologation", session.homologation)
    console.print(table)
    console.print("SG01_AUDIT_SESSION=PASS (parsing/presentation only)")
    console.print("E2E_HOMOLOGATION=BLOCKED (no signed evidence, execution or rollback verified)")
