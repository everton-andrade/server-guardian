"""Imported SG02/SG07 results cannot be promoted to verified E2E status."""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from rich.console import Console

from modules.module_01.cli.main import run
from modules.module_01.models.audit_session import AuditSessionService
from modules.module_01.models.inventory import InventoryDataError
from modules.module_01.adapters.sg07_analysis import SG07AnalysisError
from modules.module_01.views.audit_session import print_audit_session

FIXTURES = Path(__file__).parents[1] / "fixtures"


def test_session_reports_complete_but_never_verified() -> None:
    session = AuditSessionService().load(FIXTURES / "inventory.json", FIXTURES / "sg07_analysis_demo.json")
    assert session.completeness == "REPORTED_COMPLETE"
    assert session.homologation == "BLOCKED"
    assert session.observed_count == 5


def test_session_view_explicitly_unverified() -> None:
    import io
    stream = io.StringIO()
    session = AuditSessionService().load(FIXTURES / "inventory.json", FIXTURES / "sg07_analysis_demo.json")
    print_audit_session(session, Console(file=stream, force_terminal=False, width=110))
    output = stream.getvalue()
    assert "NOT AUTHENTICATED" in output
    assert "E2E_HOMOLOGATION=BLOCKED" in output
    assert "62" in output


def test_cli_requires_both_files() -> None:
    assert run(["--audit-session", "--no-color"]) == 2


def test_cli_imports_both_files() -> None:
    assert run(["--audit-session", "--no-color", "--inventory-json", str(FIXTURES / "inventory.json"),
                "--sg07-analysis-json", str(FIXTURES / "sg07_analysis_demo.json")]) == 0


def test_invalid_inventory_fails_closed(tmp_path: Path) -> None:
    path = tmp_path / "inventory.json"
    path.write_text("{}")
    with pytest.raises(InventoryDataError):
        AuditSessionService().load(path, FIXTURES / "sg07_analysis_demo.json")


def test_invalid_analysis_fails_closed(tmp_path: Path) -> None:
    path = tmp_path / "sg07.json"
    path.write_text('{"archive_integrity":"PASS","observations":{"hardening_index":200}}')
    with pytest.raises(SG07AnalysisError):
        AuditSessionService().load(FIXTURES / "inventory.json", path)


def test_uncollected_inventory_incomplete(tmp_path: Path) -> None:
    payload = json.loads((FIXTURES / "inventory.json").read_text())
    payload["observations"]["kernel"]["status"] = "unavailable"
    payload["observations"]["kernel"]["value"] = None
    path = tmp_path / "inventory.json"
    path.write_text(json.dumps(payload))
    session = AuditSessionService().load(path, FIXTURES / "sg07_analysis_demo.json")
    assert session.completeness == "INCOMPLETE"


def test_failed_integrity_hides_index(tmp_path: Path) -> None:
    payload = json.loads((FIXTURES / "sg07_analysis_demo.json").read_text())
    payload["archive_integrity"] = "FAIL"
    path = tmp_path / "analysis.json"
    path.write_text(json.dumps(payload))
    session = AuditSessionService().load(FIXTURES / "inventory.json", path)
    assert session.analysis.snapshot.index is None
    assert session.completeness == "INCOMPLETE"
