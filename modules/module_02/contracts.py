"""Validated, versioned, module-local JSON contracts."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

SCHEMA_VERSION = "0.1"
STATUSES = frozenset({"collected", "unavailable", "unsupported", "permission_denied", "error"})


def utc_now() -> str:
    """Return a UTC ISO-8601 timestamp."""
    return datetime.now(timezone.utc).isoformat()


def field(value: Any, status: str, source: str, collector: str, error: str | None = None) -> dict[str, Any]:
    """Build a provenance-bearing observation."""
    if status not in STATUSES:
        raise ValueError("Invalid collection status")
    if status != "collected" and value is not None:
        raise ValueError("Non-collected values must be null")
    if not source or not collector:
        raise ValueError("Source and collector are mandatory")
    return {"value": value, "status": status, "source": source,
            "collector": collector, "collected_at": utc_now(), "error": error}
