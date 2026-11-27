"""Strict internal schema for read-only operation history and progress."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any


class HistoryDataError(ValueError):
    """History JSON is invalid or unsafe to display."""


def _fields(value: Any, names: set[str]) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value) != names:
        raise HistoryDataError("Unexpected history fields")
    return value


def _text(value: Any, *, maximum: int = 120) -> str:
    if (not isinstance(value, str) or not 1 <= len(value) <= maximum or
            any(ord(char) < 32 or ord(char) == 127 for char in value)):
        raise HistoryDataError("Invalid history text")
    return value


def _timestamp(value: Any) -> str:
    text = _text(value, maximum=40)
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError as exc:
        raise HistoryDataError("Invalid history timestamp") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise HistoryDataError("History timestamps require a timezone")
    return text


@dataclass(frozen=True)
class Operation:
    operation_id: str
    module: str
    state: str
    progress: int | None
    timestamp: str
    description: str

    @classmethod
    def parse(cls, value: Any) -> Operation:
        data = _fields(value, {
            "operation_id", "module", "state", "progress", "timestamp", "description"
        })
        state = _text(data["state"])
        if state not in {"pending", "running", "completed", "failed", "inconclusive"}:
            raise HistoryDataError("Unknown operation state")
        progress = data["progress"]
        if progress is not None and (type(progress) is not int or not 0 <= progress <= 100):
            raise HistoryDataError("Invalid operation progress")
        if state == "pending" and progress not in (None, 0):
            raise HistoryDataError("Pending operation cannot have progress")
        if state == "completed" and progress != 100:
            raise HistoryDataError("Completed operation requires 100% progress")
        if state == "running" and progress == 100:
            raise HistoryDataError("Running operation cannot be 100%")
        return cls(
            _text(data["operation_id"], maximum=64),
            _text(data["module"], maximum=32), state, progress,
            _timestamp(data["timestamp"]), _text(data["description"]),
        )


@dataclass(frozen=True)
class History:
    source: str
    operations: tuple[Operation, ...]

    @classmethod
    def parse(cls, value: Any, *, simulated: bool) -> History:
        data = _fields(value, {"schema_version", "source", "operations"})
        if data["schema_version"] != "sg01.history.v1":
            raise HistoryDataError("Unsupported history schema")
        source = _text(data["source"])
        if source not in {"simulated", "external_unverified"}:
            raise HistoryDataError("Unknown history source")
        if (source == "simulated") != simulated:
            raise HistoryDataError("History source does not match file origin")
        raw = data["operations"]
        if not isinstance(raw, list) or len(raw) > 100:
            raise HistoryDataError("Invalid operation list")
        operations = tuple(Operation.parse(item) for item in raw)
        ids = [item.operation_id for item in operations]
        if len(ids) != len(set(ids)):
            raise HistoryDataError("Duplicate operation ID")
        return cls(source, operations)
