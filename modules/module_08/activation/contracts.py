"""Strict offline activation request and supplier-signed certificate contracts."""

from __future__ import annotations

import base64
import binascii
import json
import re
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, field_validator

from ..contracts.canonical import _object_no_duplicates, _reject_number
from ..contracts.license_models import _date_to_utc

MAX_ACTIVATION_BYTES = 8192
ACTIVATION_DOMAIN = b"SERVER-GUARDIAN-ACTIVATION-V1\x00"
_INSTALL_ID = re.compile(r"sg08-[0-9a-f]{32}\Z", re.ASCII)
_ACTIVATION_ID = re.compile(r"act-[0-9a-f]{32}\Z", re.ASCII)
_KEY_ID = re.compile(r"[a-z][a-z0-9_-]{0,63}\Z", re.ASCII)
_LICENSE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{7,127}\Z", re.ASCII)


class ActivationRequest(BaseModel):
    """Non-secret request that the customer can transfer to the issuer."""

    model_config = ConfigDict(extra="forbid", strict=True)

    schema_version: Literal[1]
    license_id: str
    installation_id: str

    @field_validator("schema_version", mode="before")
    @classmethod
    def strict_version(cls, value: object) -> object:
        if type(value) is not int:
            raise ValueError("schema_version must be integer")
        return value

    @field_validator("license_id")
    @classmethod
    def license_id_valid(cls, value: str) -> str:
        if _LICENSE_ID.fullmatch(value) is None:
            raise ValueError("invalid license id")
        return value

    @field_validator("installation_id")
    @classmethod
    def installation_id_valid(cls, value: str) -> str:
        if _INSTALL_ID.fullmatch(value) is None:
            raise ValueError("invalid installation id")
        return value


class ActivationPayload(ActivationRequest):
    """Commercial issuer binds one license to one installation."""

    activation_id: str
    issued_at: str
    issuer_key_id: str

    @field_validator("activation_id")
    @classmethod
    def activation_id_valid(cls, value: str) -> str:
        if _ACTIVATION_ID.fullmatch(value) is None:
            raise ValueError("invalid activation id")
        return value

    @field_validator("issued_at")
    @classmethod
    def time_valid(cls, value: str) -> str:
        _date_to_utc(value)
        return value

    @field_validator("issuer_key_id")
    @classmethod
    def key_id_valid(cls, value: str) -> str:
        if _KEY_ID.fullmatch(value) is None:
            raise ValueError("invalid key id")
        return value


class SignedActivation(BaseModel):
    """Signed certificate; do not include an issuer signer in client packages."""

    model_config = ConfigDict(extra="forbid", strict=True)

    schema_version: Literal[1]
    payload: ActivationPayload
    signature: str

    @field_validator("schema_version", mode="before")
    @classmethod
    def strict_version(cls, value: object) -> object:
        if type(value) is not int:
            raise ValueError("schema_version must be integer")
        return value


def canonical_json(value: dict[str, Any]) -> bytes:
    """Serialize whitelisted model fields without noncanonical numeric values."""
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
        allow_nan=False,
    ).encode("ascii")


def encode_request(request: ActivationRequest) -> bytes:
    """Produce a portable request without operational secrets."""
    return canonical_json(request.model_dump(mode="json"))


def parse_request(data: bytes) -> ActivationRequest:
    """Validate a request using the same strict JSON decoding as licenses."""
    return _parse(data, ActivationRequest)


def parse_activation(data: bytes) -> SignedActivation:
    """Validate a supplier-signed activation document."""
    return _parse(data, SignedActivation)


def _parse(data: bytes, model: type[ActivationRequest] | type[SignedActivation]) -> Any:
    if type(data) is not bytes or not 0 < len(data) <= MAX_ACTIVATION_BYTES:
        raise ValueError("invalid document size")
    try:
        value = json.loads(
            data.decode("utf-8", "strict"),
            object_pairs_hook=_object_no_duplicates,
            parse_float=_reject_number,
            parse_constant=_reject_number,
        )
        return model.model_validate(value)
    except (UnicodeError, ValueError, TypeError, RecursionError) as exc:
        raise ValueError("invalid activation document") from exc


def activation_signing_bytes(document: SignedActivation) -> bytes:
    """Bind schema version and all fields, using a unique domain prefix."""
    return ACTIVATION_DOMAIN + canonical_json({
        "schema_version": document.schema_version,
        "payload": document.payload.model_dump(mode="json"),
    })


def decode_signature(value: str) -> bytes:
    """Enforce canonical base64url encoding of an Ed25519 signature."""
    if type(value) is not str or len(value) != 86:
        raise ValueError("incorrect signature length")
    if re.fullmatch(r"[A-Za-z0-9_-]{86}", value, re.ASCII) is None:
        raise ValueError("incorrect signature alphabet")
    try:
        raw = base64.b64decode(value + "==", altchars=b"-_", validate=True)
    except (ValueError, binascii.Error) as exc:
        raise ValueError("invalid base64url") from exc
    if len(raw) != 64 or base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii") != value:
        raise ValueError("noncanonical base64url")
    return raw
