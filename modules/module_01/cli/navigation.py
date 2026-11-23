"""Standalone, extensible Rich menu with no hardening dependencies."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Iterable

from rich.console import Console
from rich.panel import Panel


@dataclass(frozen=True)
class MenuAction:
    """A single registered read-only presentation action."""

    key: str
    label: str
    render: Callable[[], None]

    def __post_init__(self) -> None:
        if (len(self.key) != 1 or not self.key.isascii()
                or not self.key.isalpha() or not self.label.strip()
                or any(ord(char) < 32 or ord(char) == 127 for char in self.label)
                or not callable(self.render)):
            raise ValueError("Invalid menu action")


class NavigationMenu:
    """Run registered views without knowing their source modules."""

    def __init__(self, actions: Iterable[MenuAction]) -> None:
        items = tuple(actions)
        keys = [item.key.lower() for item in items]
        if not items or len(set(keys)) != len(keys) or "q" in keys:
            raise ValueError("Duplicate, empty, or reserved menu action")
        self._actions = {item.key.lower(): item for item in items}

    @property
    def keys(self) -> tuple[str, ...]:
        return tuple(self._actions)

    def dispatch(self, choice: str, console: Console) -> bool:
        """Return False to quit; unknown input has no side effects."""
        key = choice.strip().lower()
        if key == "q":
            return False
        action = self._actions.get(key)
        if action is None:
            console.print("Unknown option. Choose " + ", ".join(
                key.upper() for key in self.keys) + ", or Q.")
        else:
            action.render()
        return True

    def run(self, console: Console) -> int:
        """Enter the interactive loop, exiting cleanly on EOF or interrupt."""
        caption = "    ".join(
            f"[{item.key.upper()}] {item.label}" for item in self._actions.values()
        ) + "    [Q] Quit"
        while True:
            console.print(Panel(caption, title="Navigation", markup=False))
            try:
                choice = console.input("Select: ")
            except (EOFError, KeyboardInterrupt):
                console.print()
                return 0
            if not self.dispatch(choice, console):
                return 0
