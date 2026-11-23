"""SG08 block 02: deterministic, non-mutating license-policy decisions.

The result NEVER grants authorization. Controller activation and operational
authorization are outside the scope of this module.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
import re
from typing import Mapping, Sequence

from ..contracts.license_models import _date_to_utc
from ..crypto.verifier import LicenseStatus, verify_license

# Only these feature identifiers are understood by this release.
KNOWN_FEATURES = frozenset({"inventory", "audit", "hardening", "advanced_reports"})
MAX_REGISTERED_IDS = 100_000
MAX_SERVER_ID_LEN = 128
_SERVER_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}\Z", re.ASCII)


class PolicyStatus(str, Enum):
    """Stable codes consumed by future Controller adapters."""

    PENDING_ACTIVATION = "pending_activation"
    NOT_YET_VALID = "not_yet_valid"
    EXPIRED = "expired"
    FEATURE_NOT_LICENSED = "feature_not_licensed"
    SERVER_LIMIT_EXCEEDED = "server_limit_exceeded"
    INVALID_REQUEST = "invalid_request"
    INVALID_LICENSE = "invalid_license"


@dataclass(frozen=True)
class PolicyResult:
    """Assessment without authority to begin licensed operations."""

    status: PolicyStatus
    authenticated: bool
    operation_permitted: bool = False
    license_id: str | None = None
    edition: str | None = None
    expires_at: str | None = None
    max_servers: int | None = None
    registered_servers: int | None = None
    verification_status: LicenseStatus | None = None


def _normalize_time(now: datetime | None) -> datetime:
    """Accept only timezone-aware datetimes and compare in UTC."""
    if now is None:
        return datetime.now(timezone.utc)
    if not isinstance(now, datetime) or now.tzinfo is None:
        raise ValueError("now must be a timezone-aware datetime")
    if now.utcoffset() is None:
        raise ValueError("now has no valid UTC offset")
    return now.astimezone(timezone.utc)


def _server_count(server_id: str, registered: Sequence[str]) -> int:
    """Count union without mutating the registry or admitting a server."""
    if not isinstance(server_id, str) or not 1 <= len(server_id) <= MAX_SERVER_ID_LEN:
        raise ValueError("invalid server_id")
    if _SERVER_ID.fullmatch(server_id) is None:
        raise ValueError("invalid server_id characters")
    if not isinstance(registered, (list, tuple)):
        raise ValueError("registered_server_ids must be a list or tuple")
    if len(registered) > MAX_REGISTERED_IDS:
        raise ValueError("too many registered servers")
    identities: set[str] = set()
    for identity in registered:
        if not isinstance(identity, str) or not 1 <= len(identity) <= MAX_SERVER_ID_LEN:
            raise ValueError("invalid registered server_id")
        if _SERVER_ID.fullmatch(identity) is None:
            raise ValueError("invalid registered server_id characters")
        if identity in identities:
            raise ValueError("duplicate registered server_id")
        identities.add(identity)
    identities.add(server_id)
    return len(identities)


def evaluate_license_policy(
    document: bytes,
    trusted_keys: Mapping[str, bytes],
    *,
    operation: str,
    server_id: str,
    registered_server_ids: Sequence[str],
    now: datetime | None = None,
) -> PolicyResult:
    """Evaluate signature, UTC validity, feature, and hypothetical server count.

    ``PENDING_ACTIVATION`` means *policy-eligible only*, never permission to
    execute operations. The future activation layer is mandatory.
    """
    verification = verify_license(document, trusted_keys)
    if not verification.authenticated or verification.license is None:
        return PolicyResult(
            PolicyStatus.INVALID_LICENSE,
            authenticated=False,
            verification_status=verification.status,
        )

    payload = verification.license.payload
    common = {
        "authenticated": True,
        "license_id": payload.license_id,
        "edition": payload.edition,
        "expires_at": payload.expires_at,
        "max_servers": payload.max_servers,
        "verification_status": verification.status,
    }
    try:
        utc_now = _normalize_time(now)
        if not isinstance(operation, str) or operation not in KNOWN_FEATURES:
            raise ValueError("unsupported operation")
        count = _server_count(server_id, registered_server_ids)
    except (TypeError, ValueError, OverflowError):
        return PolicyResult(PolicyStatus.INVALID_REQUEST, **common)

    details = {**common, "registered_servers": count}
    if utc_now < _date_to_utc(payload.not_before):
        return PolicyResult(PolicyStatus.NOT_YET_VALID, **details)
    if utc_now >= _date_to_utc(payload.expires_at):
        return PolicyResult(PolicyStatus.EXPIRED, **details)
    if operation not in payload.features:
        return PolicyResult(PolicyStatus.FEATURE_NOT_LICENSED, **details)
    if count > payload.max_servers:
        return PolicyResult(PolicyStatus.SERVER_LIMIT_EXCEEDED, **details)
    return PolicyResult(PolicyStatus.PENDING_ACTIVATION, **details)
