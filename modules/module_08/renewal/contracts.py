"""Strict, separately signed commercial renewal and revocation contracts."""

from __future__ import annotations

import json
import re
from typing import Any, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, StrictInt, field_validator, model_validator

from ..contracts.canonical import _object_no_duplicates, _reject_number
from ..contracts.license_models import _date_to_utc

MAX_POLICY_BYTES = 65536
RENEWAL_DOMAIN = b"SERVER-GUARDIAN-RENEWAL-V1\x00"
REVOCATION_DOMAIN = b"SERVER-GUARDIAN-REVOCATION-V1\x00"
_TOKEN = re.compile(r"[a-z][a-z0-9_-]{0,63}\Z", re.ASCII)
_LICENSE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{7,127}\Z", re.ASCII)
_ACTIVATION = re.compile(r"act-[0-9a-f]{32}\Z", re.ASCII)
_DIGEST = re.compile(r"[0-9a-f]{64}\Z", re.ASCII)
T = TypeVar("T", bound=BaseModel)


class RenewalPayload(BaseModel):
    """Authorize replacing exactly one signed license with another."""

    model_config = ConfigDict(extra="forbid", strict=True)
    license_id: str
    revision: StrictInt
    previous_sha256: str
    replacement_sha256: str
    issued_at: str
    issuer_key_id: str

    @field_validator("license_id")
    @classmethod
    def valid_license(cls, value: str) -> str:
        if not _LICENSE.fullmatch(value):
            raise ValueError("invalid license id")
        return value

    @field_validator("revision")
    @classmethod
    def valid_revision(cls, value: int) -> int:
        if not 1 <= value <= 2147483647:
            raise ValueError("invalid revision")
        return value

    @field_validator("previous_sha256", "replacement_sha256")
    @classmethod
    def valid_digest(cls, value: str) -> str:
        if not _DIGEST.fullmatch(value):
            raise ValueError("invalid sha256")
        return value

    @field_validator("issued_at")
    @classmethod
    def valid_date(cls, value: str) -> str:
        _date_to_utc(value)
        return value

    @field_validator("issuer_key_id")
    @classmethod
    def valid_key(cls, value: str) -> str:
        if not _TOKEN.fullmatch(value):
            raise ValueError("invalid key id")
        return value

    @model_validator(mode="after")
    def different(self) -> "RenewalPayload":
        if self.previous_sha256 == self.replacement_sha256:
            raise ValueError("identical license documents")
        return self


class RevocationPayload(BaseModel):
    """Supplier's signed, expiring, globally sequenced revocation snapshot."""

    model_config = ConfigDict(extra="forbid", strict=True)
    sequence: StrictInt
    issued_at: str
    expires_at: str
    issuer_key_id: str
    license_ids: list[str]
    activation_ids: list[str]
    issuer_key_ids: list[str]

    @field_validator("sequence")
    @classmethod
    def valid_sequence(cls, value: int) -> int:
        if not 1 <= value <= 2147483647:
            raise ValueError("invalid sequence")
        return value

    @field_validator("issued_at", "expires_at")
    @classmethod
    def valid_date(cls, value: str) -> str:
        _date_to_utc(value)
        return value

    @field_validator("issuer_key_id")
    @classmethod
    def valid_key(cls, value: str) -> str:
        if not _TOKEN.fullmatch(value):
            raise ValueError("invalid key id")
        return value

    @field_validator("license_ids", "activation_ids", "issuer_key_ids")
    @classmethod
    def sorted_ids(cls, values: list[str], info: Any) -> list[str]:
        pattern = {"license_ids": _LICENSE, "activation_ids": _ACTIVATION,
                   "issuer_key_ids": _TOKEN}[info.field_name]
        if len(values) > 1024 or values != sorted(set(values)):
            raise ValueError("invalid revocation identifiers")
        if any(not pattern.fullmatch(value) for value in values):
            raise ValueError("invalid revocation identifier")
        return values

    @model_validator(mode="after")
    def valid_window(self) -> "RevocationPayload":
        if _date_to_utc(self.issued_at) >= _date_to_utc(self.expires_at):
            raise ValueError("invalid revocation window")
        return self


class SignedRenewal(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    schema_version: Literal[1]
    payload: RenewalPayload
    signature: str

    @field_validator("schema_version", mode="before")
    @classmethod
    def strict_version(cls, value: object) -> object:
        if type(value) is not int:
            raise ValueError("version must be an integer")
        return value


class SignedRevocations(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    schema_version: Literal[1]
    payload: RevocationPayload
    signature: str

    @field_validator("schema_version", mode="before")
    @classmethod
    def strict_version(cls, value: object) -> object:
        if type(value) is not int:
            raise ValueError("version must be an integer")
        return value


def parse_signed(data: bytes, model: type[T]) -> T:
    """Decode without parser coercions, duplicates, extra fields, or floats."""
    if type(data) is not bytes or not 0 < len(data) <= MAX_POLICY_BYTES:
        raise ValueError("invalid signed document size")
    try:
        value = json.loads(data.decode("utf-8", "strict"),
                           object_pairs_hook=_object_no_duplicates,
                           parse_float=_reject_number, parse_constant=_reject_number)
        return model.model_validate(value)
    except (UnicodeError, ValueError, TypeError, RecursionError) as exc:
        raise ValueError("invalid signed document") from exc


def signing_bytes(document: SignedRenewal | SignedRevocations) -> bytes:
    """Domain separated, model-normalized deterministic signature input."""
    domain = RENEWAL_DOMAIN if isinstance(document, SignedRenewal) else REVOCATION_DOMAIN
    protected = {"schema_version": document.schema_version,
                 "payload": document.payload.model_dump(mode="json")}
    encoded = json.dumps(protected, sort_keys=True, separators=(",", ":"),
                         ensure_ascii=True, allow_nan=False).encode("ascii")
    return domain + encoded
