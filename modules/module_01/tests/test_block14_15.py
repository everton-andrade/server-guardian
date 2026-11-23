"""Contract-level acceptance tests for read-only evidence and E2E planning."""
from __future__ import annotations
import json
from pathlib import Path
import pytest
from modules.module_01.adapters.evidence_status import (
    EvidenceStatusError, load_evidence_status, parse_evidence_status)
from modules.module_01.models.e2e_plan import build_e2e_plan
from modules.module_01.cli.main import run

FIXTURE = Path(__file__).resolve().parent.parent / "fixtures/evidence_status_demo.json"

def test_demo_claim_is_not_authenticated():
    status = load_evidence_status(FIXTURE, simulated=True)
    assert status.signature_claim == "PASS"
    assert status.source == "simulated"
    assert build_e2e_plan(status)[-1].state == "BLOCKED"

@pytest.mark.parametrize("change", [
    {"schema_version": "2"}, {"signature_status": "VERIFIED"},
    {"authorization_status": True}, {"rollback_status": 0},
    {"execution_id": "../../secret"}, {"execution_id": "a\nb"},
    {"source_module": "SG99"}, {"extra": "key"},
])
def test_reject_untrusted_fields(change):
    data = json.loads(FIXTURE.read_text())
    data.update(change)
    with pytest.raises(EvidenceStatusError):
        parse_evidence_status(data)

def test_no_user_claim_can_unblock_e2e():
    data = json.loads(FIXTURE.read_text())
    for key in ("signature_status", "authorization_status", "rollback_status"):
        data[key] = "PASS"
    plan = build_e2e_plan(parse_evidence_status(data))
    assert all(step.state != "VERIFIED" for step in plan)
    assert plan[-1].state == "BLOCKED"

def test_external_view_is_explicitly_unverified(capsys):
    assert run(["--evidence-status-json", str(FIXTURE),
                "--evidence-status-only", "--no-color"]) == 0
    output = capsys.readouterr().out
    assert "NOT AUTHENTICATED" in output
    assert "NOT VERIFIED" in output

def test_e2e_plan_cli(capsys):
    assert run(["--e2e-plan", "--no-color"]) == 0
    output = capsys.readouterr().out
    assert "SG01_E2E_PLAN=PASS" in output
    assert "E2E_HOMOLOGATION=BLOCKED" in output

def test_e2e_plan_with_claims_always_blocked(capsys):
    assert run(["--e2e-plan", "--evidence-status-json", str(FIXTURE),
                "--no-color"]) == 0
    assert "E2E_HOMOLOGATION=BLOCKED" in capsys.readouterr().out

def test_missing_file_and_required_option(capsys, tmp_path):
    assert run(["--evidence-status-only"]) == 2
    assert run(["--evidence-status-json", str(tmp_path / "missing"),
                "--evidence-status-only"]) == 2

def test_duplicate_json_and_symlink_rejected(tmp_path):
    duplicate = tmp_path / "duplicate.json"
    duplicate.write_text('{"schema_version":"sg01-display-1","schema_version":"other"}')
    with pytest.raises(EvidenceStatusError):
        load_evidence_status(duplicate)
    link = tmp_path / "link.json"
    link.symlink_to(FIXTURE)
    with pytest.raises(EvidenceStatusError):
        load_evidence_status(link)

def test_oversize_rejected(tmp_path):
    large = tmp_path / "huge.json"
    large.write_bytes(b" " * (65536 + 1))
    with pytest.raises(EvidenceStatusError):
        load_evidence_status(large)
