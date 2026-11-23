"""Version negotiation, conservative status and CLI regression tests."""
from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest
from rich.console import Console

from modules.module_01.adapters.source_contract_json import load_source_contract
from modules.module_01.cli.application import run
from modules.module_01.models.source_contract import SourceContract, SourceContractError
from modules.module_01.views.source_contract import print_source_contract

DEMO = Path(__file__).resolve().parent.parent / "fixtures" / "source_contract_demo.json"


def payload() -> dict:
    return json.loads(DEMO.read_text())


def test_valid_contract_is_always_unverified() -> None:
    result = load_source_contract(DEMO)
    assert result.source_status == "EXTERNAL_UNVERIFIED"
    assert result.readiness == "BLOCKED"
    assert result.analysis is not None
    assert result.analysis.snapshot.index == 62


def test_inventory_without_lynis_is_blocked() -> None:
    data = payload()
    del data["sources"]["sg07"]
    assert SourceContract.parse(data).analysis is None


@pytest.mark.parametrize("change", [
    lambda p: p.update(schema_version="2"),
    lambda p: p.update(schema_version=1),
    lambda p: p.update(unexpected=True),
    lambda p: p["sources"]["sg02"].update(format="unknown"),
    lambda p: p["sources"]["sg07"].update(format="unknown"),
    lambda p: p["sources"]["sg02"]["payload"].update(schema_version="1"),
    lambda p: p["sources"]["sg07"]["payload"].update(archive_integrity="OK"),
])
def test_invalid_contract(change) -> None:
    data = payload()
    change(data)
    with pytest.raises(SourceContractError):
        SourceContract.parse(data)


def test_duplicate_keys_rejected(tmp_path: Path) -> None:
    path = tmp_path / "duplicate.json"
    path.write_text('{"schema_version":"1","schema_version":"1","sources":{}}')
    with pytest.raises(SourceContractError, match="Duplicate"):
        load_source_contract(path)


def test_symlink_rejected(tmp_path: Path) -> None:
    linked = tmp_path / "linked.json"
    linked.symlink_to(DEMO)
    with pytest.raises(SourceContractError):
        load_source_contract(linked)


def test_large_file_rejected(tmp_path: Path) -> None:
    path = tmp_path / "large.json"
    path.write_bytes(b" " * 140000)
    with pytest.raises(SourceContractError):
        load_source_contract(path)


def test_cli_contract_mode(capsys: pytest.CaptureFixture[str]) -> None:
    assert run(["--source-contract-json", str(DEMO), "--source-contract-only", "--no-color"]) == 0
    captured = capsys.readouterr().out
    assert "SG01_SOURCE_CONTRACT=PASS" in captured
    assert "E2E_HOMOLOGATION=BLOCKED" in captured


def test_cli_requires_file() -> None:
    assert run(["--source-contract-only", "--no-color"]) == 2


def test_cli_invalid_file(tmp_path: Path) -> None:
    path = tmp_path / "bad.json"
    path.write_text("{}")
    assert run(["--source-contract-json", str(path), "--no-color"]) == 2


def test_render_missing_sg07() -> None:
    data = copy.deepcopy(payload())
    del data["sources"]["sg07"]
    console = Console(record=True, no_color=True, width=90)
    print_source_contract(SourceContract.parse(data), console)
    output = console.export_text()
    assert "Not supplied" in output
    assert "NOT PERFORMED" in output
