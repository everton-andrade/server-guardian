"""Presentation-only license status; never usable for authorization."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


class LicenseDataError(ValueError):
    """Invalid license summary."""


@dataclass(frozen=True)
class LicenseSummary:
    source: str
    status: str
    product: str
    expires_at: str | None

    @classmethod
    def parse(cls, value: Any, *, simulated: bool) -> LicenseSummary:
        if not isinstance(value, dict) or set(value) != {
            "schema_version", "source", "status", "product", "expires_at"
        }:
            raise LicenseDataError("Unexpected license fields")
        if value["schema_version"] != "sg01.license.v1":
            raise LicenseDataError("Unsupported license schema")
        source = value["source"]
        if source not in ("simulated", "external_unverified") or (
            (source == "simulated") != simulated
        ):
            raise LicenseDataError("Invalid license provenance")
        status = value["status"]
        if type(status) is not str or status not in {
            "unknown", "active", "expired", "inactive", "revoked"
        }:
            raise LicenseDataError("Invalid license status")
        product = value["product"]
        if (not isinstance(product, str) or not 1 <= len(product) <= 80 or
                any(ord(char) < 32 or ord(char) == 127 for char in product)):
            raise LicenseDataError("Invalid product name")
        expiry = value["expires_at"]
        if expiry is not None:
            from datetime import datetime
            if not isinstance(expiry, str) or len(expiry) > 40:
                raise LicenseDataError("Invalid expiry timestamp")
            try:
                date = datetime.fromisoformat(expiry.replace("Z", "+00:00"))
            except ValueError as exc:
                raise LicenseDataError("Invalid expiry timestamp") from exc
            if date.tzinfo is None or date.utcoffset() is None:
                raise LicenseDataError("Expiry requires timezone")
        return cls(source, status, product, expiry)
