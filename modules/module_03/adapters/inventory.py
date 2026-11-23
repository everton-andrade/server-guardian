"""Fail-closed adapter for SG02's inventory observation envelope."""
from __future__ import annotations

from typing import Any


def parse_inventory(document: Any) -> dict[str, str | bool]:
    if not isinstance(document, dict) or document.get("schema_version") != "0.1":
        raise ValueError("Unsupported SG02 inventory schema")
    observations = document.get("observations")
    if not isinstance(observations, dict):
        raise ValueError("Missing SG02 observations")
    result: dict[str, str | bool] = {}
    for field in ("distribution", "version", "kernel", "architecture"):
        entry = observations.get(field)
        if not isinstance(entry, dict) or entry.get("status") != "collected":
            raise ValueError(f"SG02 field unverified: {field}")
        value = entry.get("value")
        if not isinstance(value, str) or not value or len(value) > 256:
            raise ValueError(f"Invalid SG02 field: {field}")
        result[field] = value
    result["supported_target"] = document.get("supported_target") is True
    return result
