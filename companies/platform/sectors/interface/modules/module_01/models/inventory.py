"""Presentation-only validation of SG02 inventory schema 0.1."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any


class InventoryDataError(ValueError):
    """Invalid or unsupported inventory payload."""


OBSERVATIONS = ("distribution", "version", "codename", "kernel", "architecture")
STATUSES = frozenset({"collected", "unavailable", "unsupported", "permission_denied", "error"})
MAX_TEXT = 256


def _text(value: Any, label: str, *, allow_none: bool = False) -> str | None:
    if value is None and allow_none:
        return None
    if not isinstance(value, str) or not value or len(value) > MAX_TEXT:
        raise InventoryDataError(f"Invalid field: {label}")
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in value):
        raise InventoryDataError(f"Control characters: {label}")
    return value


def _timestamp(value: Any, label: str) -> str:
    text = _text(value, label)
    assert isinstance(text, str)
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError as exc:
        raise InventoryDataError(f"Invalid timestamp: {label}") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise InventoryDataError(f"Missing timezone: {label}")
    return text


@dataclass(frozen=True)
class Observation:
    value: str | None
    status: str
    source: str
    collector: str
    collected_at: str
    error: str | None

    @classmethod
    def parse(cls, payload: Any, name: str) -> Observation:
        required = {"value", "status", "source", "collector", "collected_at", "error"}
        if not isinstance(payload, dict) or set(payload) != required:
            raise InventoryDataError(f"Invalid observation: {name}")
        status = payload["status"]
        if not isinstance(status, str) or status not in STATUSES:
            raise InventoryDataError(f"Invalid status: {name}")
        value = _text(payload["value"], f"{name}.value", allow_none=True)
        if (status == "collected") != (value is not None):
            raise InventoryDataError(f"Inconsistent value and status: {name}")
        error = _text(payload["error"], f"{name}.error", allow_none=True)
        source = _text(payload["source"], f"{name}.source")
        collector = _text(payload["collector"], f"{name}.collector")
        assert isinstance(source, str) and isinstance(collector, str)
        return cls(value, status, source, collector,
                   _timestamp(payload["collected_at"], f"{name}.collected_at"), error)


@dataclass(frozen=True)
class Inventory:
    collected_at: str
    supported_target: bool
    observations: dict[str, Observation]
    origin: str

    @classmethod
    def parse(cls, payload: Any, *, origin: str) -> Inventory:
        if origin not in {"simulated", "external_unverified"}:
            raise InventoryDataError("Invalid source designation")
        required = {"schema_version", "collected_at", "supported_target", "observations"}
        if not isinstance(payload, dict) or set(payload) != required:
            raise InventoryDataError("Invalid inventory structure")
        if payload["schema_version"] != "0.1":
            raise InventoryDataError("Unsupported SG02 inventory schema")
        supported = payload["supported_target"]
        if type(supported) is not bool:
            raise InventoryDataError("Invalid target support flag")
        items = payload["observations"]
        if not isinstance(items, dict) or set(items) != set(OBSERVATIONS):
            raise InventoryDataError("Unexpected inventory observations")
        observations = {name: Observation.parse(items[name], name) for name in OBSERVATIONS}
        return cls(_timestamp(payload["collected_at"], "collected_at"),
                   supported, observations, origin)
