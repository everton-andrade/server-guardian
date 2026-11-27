"""Rich read-only risk and index rendering."""
from __future__ import annotations

from rich.console import Console, Group
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from ..models.security import SecuritySnapshot


def security_view(snapshot: SecuritySnapshot) -> Group:
    """Display risk findings without granting them verified status."""
    label = ("SIMULATED SECURITY DATA — NOT AN AUDIT RESULT"
             if snapshot.source == "simulated" else
             "EXTERNAL SECURITY DATA — AUTHENTICITY NOT VERIFIED")
    summary = Table.grid(padding=(0, 2))
    summary.add_column(style="bold")
    summary.add_column()
    index = ("Not available" if snapshot.index_status == "unavailable"
             else f"{snapshot.index}/100 (reported; not verified)")
    summary.add_row("Hardening Index", index)
    counts = snapshot.counts()
    for level in ("critical", "high", "medium", "low"):
        summary.add_row(f"Open {level}", str(counts[level]))
    summary.add_row("Inconclusive findings", str(sum(f.status == "inconclusive" for f in snapshot.findings)))
    table = Table(title="Security findings", expand=True)
    table.add_column("Control")
    table.add_column("Severity")
    table.add_column("Status")
    table.add_column("Summary")
    for finding in snapshot.findings:
        table.add_row(Text(finding.control_id), Text(finding.severity.upper()),
                      Text(finding.status.upper()), Text(finding.summary))
    if not snapshot.findings:
        table.add_row("—", "—", "NOT ASSESSED", "No findings supplied; not proof of safety")
    return Group(Panel(Text(label, style="bold yellow")),
                 Panel(summary, title="Risk indicators and Hardening Index"), table)


def print_security(snapshot: SecuritySnapshot, console: Console) -> None:
    console.print(security_view(snapshot))
