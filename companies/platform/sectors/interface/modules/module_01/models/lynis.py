"""Strict presentation-only bridge format; NOT a public SG07 contract."""
from __future__ import annotations
from dataclasses import dataclass
from typing import Any

class LynisDataError(ValueError):
    """Rejected or incomplete Lynis presentation data."""

@dataclass(frozen=True)
class LynisSnapshot:
    index: int | None
    status: str
    version: str | None
    warnings: int | None
    suggestions: int | None
    origin: str

    @classmethod
    def parse(cls, payload: Any, *, simulated: bool) -> "LynisSnapshot":
        keys = {"schema_version", "origin", "hardening_index", "index_status", "lynis_version", "warnings", "suggestions"}
        if not isinstance(payload, dict) or set(payload) != keys:
            raise LynisDataError("Unexpected SG01 Lynis presentation fields")
        if payload["schema_version"] != "sg01.lynis.presentation.v1":
            raise LynisDataError("Unsupported presentation schema")
        origin = payload["origin"]
        if origin not in ("simulated", "external_unverified") or (origin == "simulated") != simulated:
            raise LynisDataError("Invalid origin")
        status = payload["index_status"]
        if status not in ("reported", "unavailable"):
            raise LynisDataError("Invalid index state")
        index = payload["hardening_index"]
        if status == "reported":
            if type(index) is not int or not 0 <= index <= 100:
                raise LynisDataError("Index must be an integer in [0,100]")
        elif index is not None:
            raise LynisDataError("Unavailable index must be null")
        version = payload["lynis_version"]
        if version is not None and (not isinstance(version, str) or not 1 <= len(version) <= 40 or not version.isprintable()):
            raise LynisDataError("Invalid Lynis version")
        counts = []
        for label in ("warnings", "suggestions"):
            value = payload[label]
            if value is not None and (type(value) is not int or not 0 <= value <= 100000):
                raise LynisDataError("Invalid " + label)
            counts.append(value)
        return cls(index, status, version, counts[0], counts[1], origin)
