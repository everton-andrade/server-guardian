"""Pure, conservative payload adapter; does not alter Module 00 transport."""

from __future__ import annotations

from typing import Any

from .consolidated import validate_section

FIELDS = ("distribution", "version", "codename", "kernel", "architecture")


def provisional_inventory_payload(section: dict[str, Any]) -> dict[str, str]:
    """Match Module 00's basic inventory field names, without claiming a signature.

    Hostname is deliberately absent: Module 02 does not currently observe it.
    This adapter must not replace the existing remote inventory automatically.
    """
    validate_section("inventory", section)
    observations = section["observations"]
    result: dict[str, str] = {}
    for key in FIELDS:
        observation = observations.get(key)
        if not isinstance(observation, dict) or observation.get("status") != "collected":
            raise ValueError(f"Required Module 00 field is unverified: {key}")
        value = observation.get("value")
        if not isinstance(value, str) or not value:
            raise ValueError(f"Invalid Module 00 field: {key}")
        result[key] = value
    return result
