"""SG08 commercial gate: advisory, fail-closed, with no privileged actions.

This adapter never invokes Module 00.  The Controller supplies trusted
server identifiers and signed artifacts; it must separately authorize all
operational work.  A result never authorizes execution or modifies state.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Mapping, Sequence

from ..activation.contracts import parse_activation
from ..activation.manager import ActivationStatus, verify_activation
from ..crypto.verifier import verify_license
from ..revocation.check import RevocationStatus, check_revocation
from ..validation.policy import PolicyStatus, evaluate_license_policy


class EntitlementStatus(str, Enum):
    """Stable client-facing commercial outcome codes."""

    ELIGIBLE = "eligible"
    INVALID_LICENSE = "invalid_license"
    INVALID_REQUEST = "invalid_request"
    NOT_YET_VALID = "not_yet_valid"
    EXPIRED = "expired"
    FEATURE_NOT_LICENSED = "feature_not_licensed"
    SERVER_LIMIT_EXCEEDED = "server_limit_exceeded"
    ACTIVATION_REQUIRED = "activation_required"
    INVALID_ACTIVATION = "invalid_activation"
    INSTALLATION_MISMATCH = "installation_mismatch"
    LICENSE_MISMATCH = "license_mismatch"
    REVOKED = "revoked"
    REVOCATION_UNKNOWN = "revocation_unknown"
    INVALID_REVOCATION = "invalid_revocation"


_POLICY_TO_ENTITLEMENT = {
    PolicyStatus.INVALID_REQUEST: EntitlementStatus.INVALID_REQUEST,
    PolicyStatus.INVALID_LICENSE: EntitlementStatus.INVALID_LICENSE,
    PolicyStatus.NOT_YET_VALID: EntitlementStatus.NOT_YET_VALID,
    PolicyStatus.EXPIRED: EntitlementStatus.EXPIRED,
    PolicyStatus.FEATURE_NOT_LICENSED: EntitlementStatus.FEATURE_NOT_LICENSED,
    PolicyStatus.SERVER_LIMIT_EXCEEDED: EntitlementStatus.SERVER_LIMIT_EXCEEDED,
}


@dataclass(frozen=True)
class EntitlementResult:
    """Commercial advisory result, expressly NOT operational authorization."""

    status: EntitlementStatus
    commercially_eligible: bool = False
    operation_permitted: bool = False
    license_id: str | None = None
    edition: str | None = None
    expires_at: str | None = None
    max_servers: int | None = None
    registered_servers: int | None = None
    revocation_sequence: int | None = None

    def as_dict(self) -> dict[str, str | bool | int | None]:
        """Structured CLI-safe snapshot without IDs of managed machines."""
        return {
            "status": self.status.value,
            "commercially_eligible": self.commercially_eligible,
            "operation_permitted": False,
            "license_id": self.license_id,
            "edition": self.edition,
            "expires_at": self.expires_at,
            "max_servers": self.max_servers,
            "registered_servers": self.registered_servers,
            "revocation_sequence": self.revocation_sequence,
        }

    def event(self) -> dict[str, str | bool]:
        """Minimal event for the caller's audit sink; never persisted here."""
        return {
            "event_type": "sg08.entitlement_evaluated",
            "status": self.status.value,
            "commercially_eligible": self.commercially_eligible,
            "operation_permitted": False,
        }


def _result(
    status: EntitlementStatus,
    *,
    license_id: str | None = None,
    edition: str | None = None,
    expires_at: str | None = None,
    max_servers: int | None = None,
    registered_servers: int | None = None,
    revocation_sequence: int | None = None,
) -> EntitlementResult:
    return EntitlementResult(
        status=status,
        commercially_eligible=status is EntitlementStatus.ELIGIBLE,
        license_id=license_id,
        edition=edition,
        expires_at=expires_at,
        max_servers=max_servers,
        registered_servers=registered_servers,
        revocation_sequence=revocation_sequence,
    )


def validate_entitlement(
    license_document: bytes,
    trusted_keys: Mapping[str, bytes],
    *,
    operation: str,
    server_id: str,
    registered_server_ids: Sequence[str],
    installation_id: str,
    activation_document: bytes | None = None,
    revocation_document: bytes | None = None,
    now: datetime | None = None,
) -> EntitlementResult:
    """Evaluate one prospective *new* licensed operation without side effects.

    All identifiers must come from the trusted caller, not arbitrary clients.
    Without a current signed revocation snapshot, results are not eligible.
    No result permits operational execution: Module 00 authorization remains
    independent.  Recovery/rollback are intentionally outside this API.
    """
    verification = verify_license(license_document, trusted_keys)
    if not verification.authenticated or verification.license is None:
        return _result(EntitlementStatus.INVALID_LICENSE)

    policy = evaluate_license_policy(
        license_document,
        trusted_keys,
        operation=operation,
        server_id=server_id,
        registered_server_ids=registered_server_ids,
        now=now,
    )
    details = {
        "license_id": policy.license_id,
        "edition": policy.edition,
        "expires_at": policy.expires_at,
        "max_servers": policy.max_servers,
        "registered_servers": policy.registered_servers,
    }
    if policy.status is not PolicyStatus.PENDING_ACTIVATION:
        return _result(
            _POLICY_TO_ENTITLEMENT.get(
                policy.status, EntitlementStatus.INVALID_LICENSE,
            ),
            **details,
        )

    if activation_document is None:
        return _result(EntitlementStatus.ACTIVATION_REQUIRED, **details)
    activated = verify_activation(
        license_document, activation_document, trusted_keys, installation_id,
    )
    activation_rejections = {
        ActivationStatus.INSTALLATION_MISMATCH: EntitlementStatus.INSTALLATION_MISMATCH,
        ActivationStatus.LICENSE_MISMATCH: EntitlementStatus.LICENSE_MISMATCH,
    }
    if not activated.activated:
        return _result(
            activation_rejections.get(
                activated.status, EntitlementStatus.INVALID_ACTIVATION,
            ),
            **details,
        )
    try:
        signed_activation = parse_activation(activation_document)
    except (TypeError, ValueError):
        return _result(EntitlementStatus.INVALID_ACTIVATION, **details)
    revocation = check_revocation(
        revocation_document,
        trusted_keys,
        license_id=verification.license.payload.license_id,
        activation_id=signed_activation.payload.activation_id,
        license_issuer_key_id=verification.license.payload.issuer_key_id,
        activation_issuer_key_id=signed_activation.payload.issuer_key_id,
        now=now,
    )
    status_map = {
        RevocationStatus.CLEAR: EntitlementStatus.ELIGIBLE,
        RevocationStatus.REVOKED: EntitlementStatus.REVOKED,
        RevocationStatus.UNKNOWN: EntitlementStatus.REVOCATION_UNKNOWN,
        RevocationStatus.INVALID_LIST: EntitlementStatus.INVALID_REVOCATION,
    }
    return _result(
        status_map[revocation.status],
        revocation_sequence=revocation.sequence,
        **details,
    )
