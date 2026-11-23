"""Rich visual presentation for validated dashboard DTOs."""
from __future__ import annotations

from rich.console import Console, Group
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from ..models.dashboard import Dashboard


def dashboard_view(data: Dashboard) -> Group:
    """Render explicit simulation labeling and no fabricated verification."""
    server = Table.grid(padding=(0, 2))
    server.add_column(style="bold")
    server.add_column()
    for key, value in data.server.items():
        server.add_row(key.replace("_", " ").title(), Text(value))

    risks = Table(title="Risk indicators", expand=True)
    risks.add_column("Critical", justify="right")
    risks.add_column("High", justify="right")
    risks.add_column("Medium", justify="right")
    risks.add_column("Low", justify="right")
    risks.add_row(*(str(data.risks[key]) for key in ("critical", "high", "medium", "low")))

    summary = Table.grid(padding=(0, 2))
    summary.add_column(style="bold")
    summary.add_column()
    summary.add_row("Overall status", data.status.upper())
    summary.add_row("Hardening Index", "Not available" if data.index is None else f"{data.index}/100")
    summary.add_row("License", data.license_status.upper() + " (unverified)")

    return Group(
        Panel(Text("SERVER GUARDIAN", justify="center", style="bold"), subtitle="CLI Dashboard"),
        Panel(Text("SIMULATED DATA — NOT AN AUDIT RESULT", style="bold yellow")),
        Panel(server, title="Server information"),
        Panel(summary, title="Security overview"),
        risks,
    )


def print_dashboard(data: Dashboard, console: Console) -> None:
    console.print(dashboard_view(data))
