"""Regression and extension tests for the SG01 CLI refactor."""
from __future__ import annotations

import io
from pathlib import Path

import pytest
from rich.console import Console

from modules.module_01.cli.arguments import build_parser, DEFAULT_INVENTORY
from modules.module_01.cli.main import run, DEFAULT_INVENTORY as LEGACY_INVENTORY
from modules.module_01.cli.navigation import MenuAction, NavigationMenu


def console_output() -> tuple[Console, io.StringIO]:
    buffer = io.StringIO()
    return Console(file=buffer, no_color=True, width=120), buffer


def test_legacy_default_path_is_stable() -> None:
    assert DEFAULT_INVENTORY == LEGACY_INVENTORY
    assert isinstance(DEFAULT_INVENTORY, Path)


def test_parser_remains_backward_compatible() -> None:
    args = build_parser().parse_args(["--inventory-only", "--no-color"])
    assert args.inventory_only and args.no_color


def test_empty_registry_rejected() -> None:
    with pytest.raises(ValueError):
        NavigationMenu([])


def test_case_insensitive_duplicates_rejected() -> None:
    with pytest.raises(ValueError):
        NavigationMenu([MenuAction("A", "First", lambda: None),
                        MenuAction("a", "Second", lambda: None)])


def test_quit_key_reserved() -> None:
    with pytest.raises(ValueError):
        NavigationMenu([MenuAction("q", "Unsafe", lambda: None)])


@pytest.mark.parametrize("key,label", [
    ("ab", "Valid"), ("1", "Valid"), ("é", "Valid"), ("a", ""),
    ("a", "Malicious\x1b[31m"),
])
def test_invalid_action_rejected(key: str, label: str) -> None:
    with pytest.raises(ValueError):
        MenuAction(key, label, lambda: None)


def test_unrecognized_action_does_not_invoke_handler() -> None:
    invoked: list[str] = []
    menu = NavigationMenu([MenuAction("a", "Audit", lambda: invoked.append("a"))])
    console, output = console_output()
    assert menu.dispatch("z", console)
    assert invoked == []
    assert "Unknown option" in output.getvalue()


def test_registered_action_dispatches_without_code_changes() -> None:
    invoked: list[str] = []
    menu = NavigationMenu([MenuAction("x", "External view", lambda: invoked.append("x"))])
    console, _ = console_output()
    assert menu.dispatch(" X ", console)
    assert invoked == ["x"]
    assert menu.keys == ("x",)


def test_quit_never_invokes_action() -> None:
    invoked: list[str] = []
    menu = NavigationMenu([MenuAction("x", "External", lambda: invoked.append("x"))])
    console, _ = console_output()
    assert not menu.dispatch("Q", console)
    assert invoked == []


def test_existing_cli_smoke_check() -> None:
    assert run(["--integration-check", "--no-color"]) == 0
    assert run(["--audit-overview", "--no-color"]) == 0
