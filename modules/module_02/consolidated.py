"""Read-only orchestration with independent collectors and validated sections."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any

from .compatibility import assess_compatibility
from .contracts import SCHEMA_VERSION, utc_now
from .environment import collect_environment
from .inventory import collect_inventory
from .network import collect_network
from .security import collect_security
from .services_packages import collect_services_packages

Collector = Callable[[], dict[str, Any]]
COLLECTORS: Mapping[str, Collector] = {
    "inventory": collect_inventory,
    "environment": collect_environment,
    "network": collect_network,
    "services": collect_services_packages,
    "security": collect_security,
}


def validate_section(name: str, section: dict[str, Any]) -> None:
    """Reject malformed collector envelopes and undocumented states."""
    if not isinstance(section, dict) or section.get("schema_version") != SCHEMA_VERSION:
        raise ValueError(f"Invalid schema in {name}")
    observations = section.get("observations")
    if not isinstance(observations, dict) or not observations:
        raise ValueError(f"Invalid observations in {name}")
    allowed = {"collected", "unavailable", "unsupported", "permission_denied", "error"}
    for key, item in observations.items():
        if not isinstance(key, str) or not isinstance(item, dict):
            raise ValueError(f"Malformed observation in {name}")
        if item.get("status") not in allowed:
            raise ValueError(f"Invalid observation status in {name}.{key}")
        if item["status"] != "collected" and item.get("value") is not None:
            raise ValueError(f"Unverified value in {name}.{key}")
        if not all(isinstance(item.get(k), str) and item[k]
                   for k in ("source", "collector", "collected_at")):
            raise ValueError(f"Missing provenance in {name}.{key}")


def collect_consolidated(
    collectors: Mapping[str, Collector] | None = None,
) -> dict[str, Any]:
    """Collect every section; report failures without fabricating observations."""
    selected = COLLECTORS if collectors is None else collectors
    if set(selected) != set(COLLECTORS):
        raise ValueError("Collector registry must contain the five known domains")
    sections: dict[str, dict[str, Any]] = {}
    failures: dict[str, str] = {}
    for name in COLLECTORS:
        try:
            section = selected[name]()
            validate_section(name, section)
            sections[name] = section
        except (OSError, ValueError, TypeError, KeyError, RuntimeError) as error:
            failures[name] = type(error).__name__

    assessment: dict[str, Any] | None = None
    if not failures:
        try:
            assessment = assess_compatibility(
                sections["inventory"], sections["environment"],
                sections["network"], sections["services"], sections["security"],
            )
        except (ValueError, TypeError, KeyError) as error:
            failures["compatibility"] = type(error).__name__
    return {
        "schema_version": SCHEMA_VERSION,
        "collected_at": utc_now(),
        "sections": sections,
        "compatibility": assessment,
        "failures": failures,
        "complete": not failures,
        "scope": "module_02_local_read_only",
    }
