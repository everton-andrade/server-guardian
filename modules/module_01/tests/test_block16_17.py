"""Security boundaries and read-only audit overview tests."""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from rich.console import Console

from modules.module_01.adapters.verification_result import (
    VerificationResultError, load_verification_result, parse_verification_result,
)
from modules.module_01.adapters.inventory_json import load_inventory
from modules.module_01.cli.main import DEFAULT_INVENTORY, run
from modules.module_01.models.audit_overview import build_audit_overview
from modules.module_01.views.audit_overview import print_audit_overview


def valid() -> dict:
    return {"schema_version": "sg01-verification-display-1", "module": "SG00",
            "execution_id": "test-01", "verifier": "example-verifier", "verdict": "PASS",
            "checks": {"signature": "PASS", "authorization": "PASS"}}


def test_parser_accepts_claim_but_not_verification() -> None:
    result = parse_verification_result(valid())
    assert result.verdict == "PASS"
    assert result.provenance == "external_unverified"


@pytest.mark.parametrize("change", [
    {"schema_version": "v2"}, {"module": "SG01"},
    {"execution_id": "../private"}, {"verdict": True},
    {"checks": {"private_key": "PASS"}},
    {"checks": {"signature": "FAIL"}},
    {"verifier": "bad\x1b[31m"},
])
def test_rejects_invalid_claims(change: dict) -> None:
    data = valid()
    data.update(change)
    with pytest.raises(VerificationResultError):
        parse_verification_result(data)


def test_rejects_extra_fields() -> None:
    data = valid()
    data["secret"] = "value"
    with pytest.raises(VerificationResultError):
        parse_verification_result(data)


def test_rejects_duplicate_json_keys(tmp_path: Path) -> None:
    path = tmp_path / "result.json"
    path.write_text('{"schema_version":"a","schema_version":"b"}')
    with pytest.raises(VerificationResultError):
        load_verification_result(path)


def test_rejects_symlink(tmp_path: Path) -> None:
    target = tmp_path / "target.json"
    target.write_text(json.dumps(valid()))
    symlink = tmp_path / "link.json"
    symlink.symlink_to(target)
    with pytest.raises(VerificationResultError):
        load_verification_result(symlink)


def test_overview_never_homologates(capsys: pytest.CaptureFixture[str]) -> None:
    inventory = load_inventory(DEFAULT_INVENTORY, simulated=True)
    overview = build_audit_overview(inventory, None, parse_verification_result(valid()), None)
    console = Console(force_terminal=False, color_system=None, width=120)
    print_audit_overview(overview, console)
    text = capsys.readouterr().out
    assert "E2E_HOMOLOGATION=BLOCKED" in text
    assert "UNAUTHENTICATED" in text


def test_cli_16_17_demo(capsys: pytest.CaptureFixture[str]) -> None:
    path = Path(__file__).resolve().parents[1] / "fixtures/verification_result_demo.json"
    assert run(["--verification-result-json", str(path), "--audit-overview", "--no-color"]) == 0
    assert "E2E_HOMOLOGATION=BLOCKED" in capsys.readouterr().out
    assert run(["--verification-result-json", str(path), "--verification-result-only", "--no-color"]) == 0
    assert "UNAUTHENTICATED" in capsys.readouterr().out


def test_missing_verification_json(capsys: pytest.CaptureFixture[str]) -> None:
    assert run(["--verification-result-only", "--no-color"]) == 2
    assert "Supply --verification-result-json" in capsys.readouterr().err
