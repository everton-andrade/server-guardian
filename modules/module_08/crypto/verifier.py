"""Read-only Ed25519 verification: no issuer or private-key facilities."""

from __future__ import annotations

import base64
import binascii
from dataclasses import dataclass
from enum import Enum
from typing import Mapping

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from ..contracts.canonical import (
    UnsupportedVersionError,
    parse_document,
    signing_bytes,
)
from ..contracts.license_models import SignedLicense


class LicenseStatus(str, Enum):
    VALID_SIGNATURE = "valid_signature"
    INVALID_FORMAT = "invalid_format"
    UNSUPPORTED_VERSION = "unsupported_version"
    UNKNOWN_ISSUER = "unknown_issuer"
    INVALID_SIGNATURE = "invalid_signature"


@dataclass(frozen=True)
class VerificationResult:
    """Cryptographic result only; never grants operational authorization."""

    status: LicenseStatus
    license: SignedLicense | None = None

    @property
    def authenticated(self) -> bool:
        return self.status is LicenseStatus.VALID_SIGNATURE


def _decode_signature(value: str) -> bytes:
    if len(value) != 86 or not value.isascii():
        raise ValueError("invalid signature encoding")
    if any(char not in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_" for char in value):
        raise ValueError("invalid signature alphabet")
    try:
        raw = base64.b64decode(value + "==", altchars=b"-_", validate=True)
    except (ValueError, binascii.Error) as exc:
        raise ValueError("invalid base64url signature") from exc
    if len(raw) != 64 or base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii") != value:
        raise ValueError("noncanonical signature encoding")
    return raw


def verify_license(
    document: bytes,
    trusted_keys: Mapping[str, bytes],
) -> VerificationResult:
    """Authenticate an offline license using a caller-provided trust store."""
    try:
        license_doc = parse_document(document)
    except UnsupportedVersionError:
        return VerificationResult(LicenseStatus.UNSUPPORTED_VERSION)
    except ValueError:
        return VerificationResult(LicenseStatus.INVALID_FORMAT)
    # Pydantic Literal rejects other versions; report the distinction safely.
    key_bytes = trusted_keys.get(license_doc.payload.issuer_key_id)
    if key_bytes is None:
        return VerificationResult(LicenseStatus.UNKNOWN_ISSUER)
    try:
        signature = _decode_signature(license_doc.signature)
        if not isinstance(key_bytes, bytes) or len(key_bytes) != 32:
            return VerificationResult(LicenseStatus.UNKNOWN_ISSUER)
        key = Ed25519PublicKey.from_public_bytes(key_bytes)
        key.verify(signature, signing_bytes(license_doc))
    except (InvalidSignature, ValueError, TypeError):
        return VerificationResult(LicenseStatus.INVALID_SIGNATURE)
    return VerificationResult(LicenseStatus.VALID_SIGNATURE, license_doc)
