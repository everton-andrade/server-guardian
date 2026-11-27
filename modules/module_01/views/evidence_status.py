"""Human-readable external evidence claims."""
from __future__ import annotations
from rich.console import Console
from rich.table import Table
from ..adapters.evidence_status import EvidenceStatus

def print_evidence_status(value: EvidenceStatus, console: Console) -> None:
    table = Table(title="External evidence declarations — NOT AUTHENTICATED")
    table.add_column("Field")
    table.add_column("Reported value")
    for name, item in (("Module", value.source_module),
                       ("Execution ID", value.execution_id),
                       ("Signature", value.signature_claim),
                       ("Authorization", value.authorization_claim),
                       ("Rollback", value.rollback_claim),
                       ("Source", value.source)):
        table.add_row(name, item)
    console.print(table)
    console.print("NOT AUTHENTICATED — external status declarations")
    console.print("NOT VERIFIED: JSON claims are not signature checks or execution receipts")
