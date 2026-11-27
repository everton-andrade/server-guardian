"""Strict, versioned commercial-license data contracts."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, ConfigDict, StrictInt, field_validator, model_validator

_TOKEN = re.compile(r"[a-z][a-z0-9_-]{0,63}\Z", re.ASCII)
_LICENSE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{7,127}\Z", re.ASCII)
_DATE = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z\Z", re.ASCII)


def _date_to_utc(value: str) -> datetime:
    """Accept exactly UTC seconds, with no offsets or ambiguous syntax."""
    if _DATE.fullmatch(value) is None:
        raise ValueError("timestamp must use YYYY-MM-DDTHH:MM:SSZ")
    try:
        parsed = datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
    except ValueError as exc:
        raise ValueError("invalid UTC timestamp") from exc
    if parsed.strftime("%Y-%m-%dT%H:%M:%SZ") != value:
        raise ValueError("noncanonical UTC timestamp")
    return parsed.replace(tzinfo=timezone.utc)


class LicensePayload(BaseModel):
    """All fields protected by a commercial signature."""

    model_config = ConfigDict(extra="forbid", strict=True)

    license_id: str
    product: Literal["server-guardian"]
    edition: Literal["professional"]
    issued_at: str
    not_before: str
    expires_at: str
    max_servers: StrictInt
    features: list[str]
    issuer_key_id: str

    @field_validator("license_id")
    @classmethod
    def validate_license_id(cls, value: str) -> str:
        if _LICENSE_ID.fullmatch(value) is None:
            raise ValueError("invalid license_id")
        return value

    @field_validator("issuer_key_id")
    @classmethod
    def validate_key_id(cls, value: str) -> str:
        if _TOKEN.fullmatch(value) is None:
            raise ValueError("invalid issuer_key_id")
        return value

    @field_validator("issued_at", "not_before", "expires_at")
    @classmethod
    def validate_timestamp(cls, value: str) -> str:
        _date_to_utc(value)
        return value

    @field_validator("max_servers")
    @classmethod
    def validate_max_servers(cls, value: int) -> int:
        if not 1 <= value <= 100000:
            raise ValueError("max_servers out of range")
        return value

    @field_validator("features")
    @classmethod
    def validate_features(cls, values: list[str]) -> list[str]:
        if not 1 <= len(values) <= 32:
            raise ValueError("features count out of range")
        if any(_TOKEN.fullmatch(value) is None for value in values):
            raise ValueError("invalid feature token")
        if values != sorted(set(values)):
            raise ValueError("features must be unique and sorted")
        return values

    @model_validator(mode="after")
    def validate_dates(self) -> "LicensePayload":
        if not (
            _date_to_utc(self.issued_at)
            <= _date_to_utc(self.not_before)
            < _date_to_utc(self.expires_at)
        ):
            raise ValueError("invalid license date ordering")
        return self


class SignedLicense(BaseModel):
    """Transport envelope; signature protects version and payload."""

    model_config = ConfigDict(extra="forbid", strict=True)

    schema_version: Literal[1]

    @field_validator("schema_version", mode="before")
    @classmethod
    def validate_schema_version(cls, value: object) -> object:
        if type(value) is not int:
            raise ValueError("schema_version must be an integer")
        return value
    payload: LicensePayload
    signature: str
