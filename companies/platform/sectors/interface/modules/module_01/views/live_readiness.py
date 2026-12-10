"""Terminal presentation of local inputs and E2E blockers."""
from __future__ import annotations
from rich.console import Console
from rich.table import Table
from ..models.live_readiness import ReadinessReport

def print_live_readiness(result: ReadinessReport, console: Console) -> None:
    table = Table(title='SG01 / Ubuntu 22.04 E2E preflight — READ ONLY')
    table.add_column('Input')
    table.add_column('Status')
    table.add_row('SG02 native inventory 0.1', 'REPORTED COMPLETE (unverified)' if result.sg02_complete else 'MISSING / INCOMPLETE')
    table.add_row('SG07 provisional summary', 'INDEX REPORTED (unverified)' if result.sg07_has_index else 'MISSING / INCOMPLETE')
    console.print(table)
    for blocker in result.blockers:
        console.print('BLOCKED: ' + blocker, markup=False)
    console.print('SG01_LIVE_PREFLIGHT=PASS (local parsing only)')
    console.print('E2E_HOMOLOGATION=BLOCKED (independent verification required)')
