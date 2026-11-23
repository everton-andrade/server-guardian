"""Read-only SG00/SG08 decision composition for controller planning.

This bridge never issues authorization tokens, begins transactions or calls
privileged operations.  Only a trusted Controller may supply the operational
preflight decision; it must still independently authenticate each action.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any

from .controller import EntitlementResult, EntitlementStatus


class RequestKind(str, Enum):
    """Explicit Controller workflow entry points."""

    NEW_HARDENING = "new_hardening"
    CONTINUE_TRANSACTION = "continue_transaction"
    ROLLBACK = "rollback"
    RECOVER_TRANSACTION = "recover_transaction"
    RECOVER_CONNECTIVITY = "recover_connectivity"
    VERIFY_EVIDENCE = "verify_evidence"
    EXPORT_EXISTING_REPORT = "export_existing_report"
    RECOVERY_DIAGNOSTIC = "recovery_diagnostic"


class GateStatus(str, Enum):
    """Advisory plan outcomes; never permission to execute."""

    READY_FOR_PLANNING = "ready_for_planning"
    RECOVERY_NOT_LICENSE_GATED = "recovery_not_license_gated"
    CONTINUATION_NOT_LICENSE_GATED = "continuation_not_license_gated"
    DENIED_OPERATIONAL = "denied_operational"
    DENIED_COMMERCIAL = "denied_commercial"
    INVALID_CONTEXT = "invalid_context"


@dataclass(frozen=True)
class GateResult:
    """Structured decision that cannot authorize real execution."""

    status: GateStatus
    commercially_eligible: bool
    operational_preflight_approved: bool
    execution_permitted: bool = False

    def as_dict(self) -> dict[str, str | bool]:
        return {
            "status": self.status.value,
            "commercially_eligible": self.commercially_eligible,
            "operational_preflight_approved": self.operational_preflight_approved,
            "execution_permitted": False,
        }


def _operational_preflight_approved(decision: Any) -> bool:
    """Validate SG00 PolicyResult by its stable read-only decision value.

    SG00's allow_* outcomes mean preflight/planning ONLY, never application.
    The caller must obtain this object from the trusted SG00 evaluator.
    """
    value = getattr(getattr(decision, "decision", None), "value", None)
    return type(value) is str and value in {"allow_precheck", "allow_planning"}


def evaluate_sg00_sg08_gate(
    request_kind: RequestKind,
    operational_result: Any,
    *,
    entitlement: EntitlementResult | None = None,
    existing_transaction_verified: bool = False,
) -> GateResult:
    """Combine advisory results; never invoke operations or change state.

    ``existing_transaction_verified`` is an assertion by the *trusted*
    Controller about its authenticated, persistent transaction journal.
    Untrusted clients must never set it.  Recovery is never license-gated.
    """
    if type(request_kind) is not RequestKind:
        return GateResult(GateStatus.INVALID_CONTEXT, False, False)
    if type(existing_transaction_verified) is not bool:
        return GateResult(GateStatus.INVALID_CONTEXT, False, False)

    operational_ok = _operational_preflight_approved(operational_result)
    if not operational_ok:
        return GateResult(GateStatus.DENIED_OPERATIONAL, False, False)

    if request_kind is RequestKind.NEW_HARDENING:
        if existing_transaction_verified:
            return GateResult(GateStatus.INVALID_CONTEXT, False, True)
        eligible = (
            type(entitlement) is EntitlementResult
            and entitlement.status is EntitlementStatus.ELIGIBLE
            and entitlement.commercially_eligible is True
            and entitlement.operation_permitted is False
        )
        if not eligible:
            return GateResult(GateStatus.DENIED_COMMERCIAL, False, True)
        return GateResult(GateStatus.READY_FOR_PLANNING, True, True)

    if request_kind is RequestKind.CONTINUE_TRANSACTION:
        if not existing_transaction_verified:
            return GateResult(GateStatus.INVALID_CONTEXT, False, True)
        return GateResult(GateStatus.CONTINUATION_NOT_LICENSE_GATED, False, True)

    return GateResult(GateStatus.RECOVERY_NOT_LICENSE_GATED, False, True)
