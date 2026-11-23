"""Present external verifier declarations (never authentication)."""
from __future__ import annotations

from rich.console import Console
from rich.table import Table

from ..adapters.verification_result import VerificationResult


def print_verification_result(value: VerificationResult, console: Console) -> None:
    table = Table(title="External verification declaration — UNAUTHENTICATED")
    table.add_column("Field")
    table.add_column("Reported value")
    for name, text in (("Module", value.module), ("Execution ID", value.execution_id),
                       ("Verifier name", value.verifier), ("Verdict", value.verdict),
                       ("Provenance", value.provenance)):
        table.add_row(name, text)
    for name, status in value.checks:
        table.add_row(name, status)
    console.print(table)
    console.print("NOT VERIFIED — SG01 does not authenticate the reporting verifier")
