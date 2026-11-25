"""SG01 Block 02 contract, adversarial input and presentation tests."""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from rich.console import Console

from modules.module_01.adapters.inventory_json import load_inventory
from modules.module_01.cli.main import run
from modules.module_01.models.inventory import Inventory, InventoryDataError
from modules.module_01.views.inventory import print_inventory

FIXTURE = Path(__file__).resolve().parent.parent / "fixtures" / "inventory.json"


def sample() -> dict[str, object]:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def test_example_and_view() -> None:
    inventory = load_inventory(FIXTURE, simulated=True)
    console = Console(record=True, width=90, force_terminal=False)
    print_inventory(inventory, console)
    output = console.export_text()
    assert "SIMULATED INVENTORY" in output
    assert "ubuntu" in output
    assert "SG02 inventory 0.1" in output


def test_external_is_unverified(tmp_path: Path) -> None:
    source = tmp_path / "inventory.json"
    source.write_text(FIXTURE.read_text(encoding="utf-8"), encoding="utf-8")
    data = load_inventory(source)
    console = Console(record=True, width=90)
    print_inventory(data, console)
    assert "AUTHENTICITY NOT VERIFIED" in console.export_text()


def test_cli_inventory_batch(capsys: pytest.CaptureFixture[str]) -> None:
    assert run(["--inventory-only", "--non-interactive", "--no-color"]) == 0
    assert "SIMULATED INVENTORY" in capsys.readouterr().out


@pytest.mark.parametrize("change", [
    lambda p: p.update(schema_version="0.2"),
    lambda p: p.update(supported_target=1),
    lambda p: p.update(collected_at="2026-01-01"),
    lambda p: p["observations"].pop("kernel"),
    lambda p: p["observations"]["kernel"].update(status="collected", value=None),
    lambda p: p["observations"]["kernel"].update(status="error", value="Linux"),
    lambda p: p["observations"]["kernel"].update(value="bad\x1b[1m"),
    lambda p: p["observations"]["kernel"].update(error="bad\nline"),
    lambda p: p["observations"]["kernel"].update(extra="unexpected"),
    lambda p: p["observations"]["kernel"].update(collected_at="yesterday"),
])
def test_invalid_contract(change: object) -> None:
    payload = sample()
    change(payload)
    with pytest.raises(InventoryDataError):
        Inventory.parse(payload, origin="simulated")


def test_duplicate_json_keys(tmp_path: Path) -> None:
    path = tmp_path / "duplicate.json"
    path.write_text('{"schema_version":"0.1","schema_version":"0.1"}', encoding="utf-8")
    with pytest.raises(InventoryDataError, match="Duplicate"):
        load_inventory(path)


def test_symlink_and_oversize(tmp_path: Path) -> None:
    link = tmp_path / "link.json"
    link.symlink_to(FIXTURE)
    with pytest.raises(InventoryDataError):
        load_inventory(link)
    large = tmp_path / "large.json"
    large.write_bytes(b" " * 65537)
    with pytest.raises(InventoryDataError, match="too large"):
        load_inventory(large)


def test_cli_invalid_inventory(tmp_path: Path) -> None:
    invalid = tmp_path / "invalid.json"
    invalid.write_text("{}", encoding="utf-8")
    assert run(["--inventory-json", str(invalid), "--inventory-only"]) == 2


def test_failed_observation_display() -> None:
    payload = sample()
    payload["observations"]["kernel"].update(value=None, status="permission_denied")
    inventory = Inventory.parse(payload, origin="external_unverified")
    console = Console(record=True, width=95)
    print_inventory(inventory, console)
    output = console.export_text()
    assert "PERMISSION_DENIED" in output
    assert "Not available" in output
