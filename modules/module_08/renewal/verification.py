"""Authenticate renewals and signed revocation lists, with no private keys."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from enum import Enum
from typing import Mapping

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from ..activation.contracts import decode_signature
from ..contracts.license_models import _date_to_utc
from ..crypto.verifier import verify_license
from .contracts import (SignedRenewal, SignedRevocations, parse_signed,
                        signing_bytes)


class DocumentStatus(str, Enum):
    VALID = "valid"
    INVALID_FORMAT = "invalid_format"
    UNKNOWN_ISSUER = "unknown_issuer"
    INVALID_SIGNATURE = "invalid_signature"
    INVALID_CHAIN = "invalid_chain"


@dataclass(frozen=True)
class DocumentResult:
    status: DocumentStatus
    document: SignedRenewal | SignedRevocations | None = None

    @property
    def authenticated(self) -> bool:
        return self.status is DocumentStatus.VALID


def _verify(data: bytes, keys: Mapping[str, bytes],
            model: type[SignedRenewal] | type[SignedRevocations]) -> DocumentResult:
    try:
        document = parse_signed(data, model)
        issuer = keys.get(document.payload.issuer_key_id)
        if type(issuer) is not bytes or len(issuer) != 32:
            return DocumentResult(DocumentStatus.UNKNOWN_ISSUER)
        signature = decode_signature(document.signature)
        Ed25519PublicKey.from_public_bytes(issuer).verify(signature,
                                                           signing_bytes(document))
    except (TypeError, ValueError):
        return DocumentResult(DocumentStatus.INVALID_FORMAT)
    except InvalidSignature:
        return DocumentResult(DocumentStatus.INVALID_SIGNATURE)
    return DocumentResult(DocumentStatus.VALID, document)


def verify_revocations(data: bytes, keys: Mapping[str, bytes]) -> DocumentResult:
    """Authenticate a supplier list; freshness is evaluated separately."""
    return _verify(data, keys, SignedRevocations)


def verify_renewal(data: bytes, previous: bytes, replacement: bytes,
                   keys: Mapping[str, bytes]) -> DocumentResult:
    """Verify a signed replacement chain link and both signed licenses."""
    result = _verify(data, keys, SignedRenewal)
    if not result.authenticated or not isinstance(result.document, SignedRenewal):
        return result
    old = verify_license(previous, keys)
    new = verify_license(replacement, keys)
    if not old.authenticated or not new.authenticated:
        return DocumentResult(DocumentStatus.INVALID_CHAIN)
    if old.license is None or new.license is None:
        return DocumentResult(DocumentStatus.INVALID_CHAIN)
    payload = result.document.payload
    old_license, new_license = old.license.payload, new.license.payload
    if (payload.previous_sha256 != hashlib.sha256(previous).hexdigest()
            or payload.replacement_sha256 != hashlib.sha256(replacement).hexdigest()
            or old_license.license_id != payload.license_id
            or new_license.license_id != payload.license_id
            or _date_to_utc(new_license.issued_at) < _date_to_utc(old_license.issued_at)
            or _date_to_utc(new_license.expires_at) < _date_to_utc(old_license.expires_at)
            or _date_to_utc(payload.issued_at) < _date_to_utc(old_license.issued_at)):
        return DocumentResult(DocumentStatus.INVALID_CHAIN)
    return result
