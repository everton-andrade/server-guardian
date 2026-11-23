"""Deterministic read-only checks of SG01 packaged fixtures."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from rich.console import Console

from .history_json import load_history
from .inventory_json import load_inventory
from .json_fixture import load_dashboard
from .license_json import load_license
from .security_json import load_security
from ..models.inventory_assurance import summarize_inventory
from ..views.dashboard import print_dashboard
from ..views.inventory import print_inventory
from ..views.inventory_assurance import print_inventory_assurance
from ..views.license import print_license
from ..views.security import print_security
from ..views.history import print_history


@dataclass(frozen=True)
class CheckResult:
    successful: bool
    checks: tuple[str, ...]
    failure: str | None


def check_fixtures(fixtures: Path) -> CheckResult:
    """Validate local demonstration fixtures and exercise their views."""
    completed: list[str] = []
    try:
        console = Console(file=None, width=100, no_color=True, quiet=True)
        dashboard = load_dashboard(fixtures / "dashboard.json")
        print_dashboard(dashboard, console)
        completed.append("dashboard")
        inventory = load_inventory(fixtures / "inventory.json", simulated=True)
        print_inventory(inventory, console)
        print_inventory_assurance(inventory, console)
        summarize_inventory(inventory)
        completed.append("inventory")
        security = load_security(fixtures / "security.json", simulated=True)
        print_security(security, console)
        completed.append("security")
        history = load_history(fixtures / "history.json", simulated=True)
        print_history(history, console)
        completed.append("history")
        license_data = load_license(fixtures / "license.json", simulated=True)
        print_license(license_data, console)
        completed.append("license")
    except (ValueError, OSError, TypeError, KeyError, AttributeError) as exc:
        return CheckResult(False, tuple(completed), type(exc).__name__)
    return CheckResult(True, tuple(completed), None)
