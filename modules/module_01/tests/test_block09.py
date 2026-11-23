"""SG02 read-only coverage integration and fail-closed handling."""
import json
from pathlib import Path

from rich.console import Console

from modules.module_01.adapters.inventory_json import load_inventory
from modules.module_01.cli.main import run
from modules.module_01.models.inventory import Inventory
from modules.module_01.models.inventory_assurance import summarize_inventory
from modules.module_01.views.inventory_assurance import print_inventory_assurance

FIXTURE = Path(__file__).resolve().parent.parent / "fixtures/inventory.json"


def test_complete_reported_not_verified():
    summary = summarize_inventory(load_inventory(FIXTURE, simulated=True))
    assert summary.complete
    assert summary.collected == 5
    assert summary.source == "simulated"


def test_partial_collection_not_success():
    payload = json.loads(FIXTURE.read_text())
    payload["observations"]["kernel"].update(status="error", value=None, error="unavailable")
    summary = summarize_inventory(Inventory.parse(payload, origin="external_unverified"))
    assert not summary.complete
    assert summary.incomplete == 1
    assert summary.status == "INCOMPLETE"


def test_external_unverified_display(tmp_path, capsys):
    path = tmp_path / "real.json"
    path.write_bytes(FIXTURE.read_bytes())
    assert run(["--inventory-json", str(path), "--sg02-summary", "--no-color"]) == 0
    out = capsys.readouterr().out
    assert "external_unverified" in out
    assert "NOT VERIFIED" in out


def test_invalid_external_fails_closed(tmp_path, capsys):
    path = tmp_path / "bad.json"
    path.write_text('{"schema_version":"0.1"}')
    assert run(["--inventory-json", str(path), "--sg02-summary"]) == 2
    assert "Inventory unavailable" in capsys.readouterr().err


def test_inventory_summary_view(capsys):
    console = Console(width=95, no_color=True)
    print_inventory_assurance(load_inventory(FIXTURE, simulated=True), console)
    assert "NOT VERIFIED" in capsys.readouterr().out
