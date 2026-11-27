"""Strict, presentation-only dashboard DTOs; no security assertions."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


class DashboardDataError(ValueError):
    """Invalid or misleading dashboard payload."""


def _object(value: Any, required: set[str], label: str) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value) != required:
        raise DashboardDataError(f"Invalid fields: {label}")
    return value


def _string(value: Any, label: str, *, max_length: int = 100) -> str:
    if not isinstance(value, str) or not 1 <= len(value) <= max_length:
        raise DashboardDataError(f"Invalid text: {label}")
    if any(ord(char) < 32 or ord(char) == 127 for char in value):
        raise DashboardDataError(f"Control characters: {label}")
    return value


def _count(value: Any, label: str) -> int:
    if type(value) is not int or not 0 <= value <= 1_000_000:
        raise DashboardDataError(f"Invalid count: {label}")
    return value


@dataclass(frozen=True)
class Dashboard:
    """Validated snapshot for visualization, never an authorization decision."""

    source: str
    server: dict[str, str]
    status: str
    index: int | None
    risks: dict[str, int]
    license_status: str

    @classmethod
    def from_dict(cls, payload: Any) -> Dashboard:
        root = _object(payload, {"schema_version", "source", "server", "status",
                                 "hardening_index", "risks", "license"}, "root")
        if root["schema_version"] != "sg01.dashboard.v1":
            raise DashboardDataError("Unsupported dashboard schema")
        source = _string(root["source"], "source")
        if source != "simulated":
            raise DashboardDataError("Only explicitly simulated data is supported in Block 01")
        server_data = _object(root["server"], {"hostname", "distribution", "kernel",
                                              "architecture"}, "server")
        server = {key: _string(value, key) for key, value in server_data.items()}
        status = _string(root["status"], "status")
        if status not in {"unknown", "warning", "failure", "success"}:
            raise DashboardDataError("Unknown overall status")
        index = root["hardening_index"]
        if index is not None and (type(index) is not int or not 0 <= index <= 100):
            raise DashboardDataError("Invalid Hardening Index")
        risks_data = _object(root["risks"], {"critical", "high", "medium", "low"}, "risks")
        risks = {key: _count(value, key) for key, value in risks_data.items()}
        license_data = _object(root["license"], {"status"}, "license")
        license_status = _string(license_data["status"], "license.status")
        if license_status not in {"unknown", "active", "expired", "inactive"}:
            raise DashboardDataError("Invalid license status")
        return cls(source, server, status, index, risks, license_status)
