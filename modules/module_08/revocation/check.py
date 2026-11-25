"""Evaluate a signed revocation snapshot without authorizing any operation."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Mapping

from ..contracts.license_models import _date_to_utc
from ..validation.policy import _normalize_time
from ..renewal.contracts import SignedRevocations
from ..renewal.verification import verify_revocations


class RevocationStatus(str, Enum):
    CLEAR = "clear"
    REVOKED = "revoked"
    UNKNOWN = "unknown"
    INVALID_LIST = "invalid_list"


@dataclass(frozen=True)
class RevocationResult:
    status: RevocationStatus
    sequence: int | None = None


def check_revocation(document: bytes | None, trusted_keys: Mapping[str, bytes],
                     *, license_id: str, activation_id: str,
                     license_issuer_key_id: str, activation_issuer_key_id: str,
                     now: datetime | None = None) -> RevocationResult:
    """Unknown/stale lists never yield a 'clear' decision."""
    if document is None:
        return RevocationResult(RevocationStatus.UNKNOWN)
    verified = verify_revocations(document, trusted_keys)
    if not verified.authenticated or not isinstance(verified.document, SignedRevocations):
        return RevocationResult(RevocationStatus.INVALID_LIST)
    payload = verified.document.payload
    try:
        current = _normalize_time(now)
    except (ValueError, TypeError, OverflowError):
        return RevocationResult(RevocationStatus.INVALID_LIST)
    if (license_id in payload.license_ids
            or activation_id in payload.activation_ids
            or license_issuer_key_id in payload.issuer_key_ids
            or activation_issuer_key_id in payload.issuer_key_ids):
        return RevocationResult(RevocationStatus.REVOKED, payload.sequence)
    if current < _date_to_utc(payload.issued_at) or current >= _date_to_utc(payload.expires_at):
        return RevocationResult(RevocationStatus.UNKNOWN, payload.sequence)
    return RevocationResult(RevocationStatus.CLEAR, payload.sequence)
