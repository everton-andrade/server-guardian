"""No-write tests for the SG00/SG08 planning-only composition."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

import pytest

from modules.module_08.adapters.controller import EntitlementResult, EntitlementStatus
from modules.module_08.adapters.sg00_preflight_bridge import (
    GateResult,
    GateStatus,
    RequestKind,
    evaluate_sg00_sg08_gate,
)


class Decision(str, Enum):
    ALLOW_PRECHECK = "allow_precheck"
    ALLOW_PLANNING = "allow_planning"
    DENY = "deny"


@dataclass(frozen=True)
class OperationalResult:
    decision: Decision


ALLOW = OperationalResult(Decision.ALLOW_PLANNING)
DENY = OperationalResult(Decision.DENY)
ELIGIBLE = EntitlementResult(status=EntitlementStatus.ELIGIBLE, commercially_eligible=True)


def gate(kind: RequestKind, *, operational: OperationalResult = ALLOW,
         entitlement: EntitlementResult | None = None,
         existing: bool = False) -> GateResult:
    return evaluate_sg00_sg08_gate(
        kind, operational, entitlement=entitlement,
        existing_transaction_verified=existing,
    )


def test_new_hardening_requires_commercial_eligibility() -> None:
    assert gate(RequestKind.NEW_HARDENING).status is GateStatus.DENIED_COMMERCIAL
    assert gate(RequestKind.NEW_HARDENING, entitlement=ELIGIBLE).status is GateStatus.READY_FOR_PLANNING


def test_expired_license_denies_new_operation() -> None:
    expired = EntitlementResult(status=EntitlementStatus.EXPIRED)
    assert gate(RequestKind.NEW_HARDENING, entitlement=expired).status is GateStatus.DENIED_COMMERCIAL


def test_bogus_commercial_result_denies() -> None:
    untrusted = {"status": "eligible", "commercially_eligible": True}
    result = evaluate_sg00_sg08_gate(RequestKind.NEW_HARDENING, ALLOW, entitlement=untrusted)  # type: ignore[arg-type]
    assert result.status is GateStatus.DENIED_COMMERCIAL


def test_operational_deny_cannot_be_overridden() -> None:
    assert gate(RequestKind.NEW_HARDENING, operational=DENY, entitlement=ELIGIBLE).status is GateStatus.DENIED_OPERATIONAL


def test_unknown_operational_result_fails_closed() -> None:
    result = evaluate_sg00_sg08_gate(RequestKind.NEW_HARDENING, object(), entitlement=ELIGIBLE)
    assert result.status is GateStatus.DENIED_OPERATIONAL


@pytest.mark.parametrize("kind", [
    RequestKind.ROLLBACK,
    RequestKind.RECOVER_TRANSACTION,
    RequestKind.RECOVER_CONNECTIVITY,
    RequestKind.VERIFY_EVIDENCE,
    RequestKind.EXPORT_EXISTING_REPORT,
    RequestKind.RECOVERY_DIAGNOSTIC,
])
def test_recovery_is_not_license_gated(kind: RequestKind) -> None:
    assert gate(kind).status is GateStatus.RECOVERY_NOT_LICENSE_GATED


def test_recovery_still_needs_operational_preflight() -> None:
    assert gate(RequestKind.ROLLBACK, operational=DENY).status is GateStatus.DENIED_OPERATIONAL


def test_existing_transaction_does_not_recheck_license() -> None:
    assert gate(RequestKind.CONTINUE_TRANSACTION, existing=True).status is GateStatus.CONTINUATION_NOT_LICENSE_GATED


def test_unverified_continuation_denied() -> None:
    assert gate(RequestKind.CONTINUE_TRANSACTION).status is GateStatus.INVALID_CONTEXT


def test_existing_cannot_claim_new_start() -> None:
    assert gate(RequestKind.NEW_HARDENING, entitlement=ELIGIBLE, existing=True).status is GateStatus.INVALID_CONTEXT


def test_invalid_context_type_rejected() -> None:
    result = evaluate_sg00_sg08_gate("new_hardening", ALLOW, entitlement=ELIGIBLE)  # type: ignore[arg-type]
    assert result.status is GateStatus.INVALID_CONTEXT


def test_boolean_transaction_assertion_rejected() -> None:
    result = evaluate_sg00_sg08_gate(RequestKind.CONTINUE_TRANSACTION, ALLOW, existing_transaction_verified=1)  # type: ignore[arg-type]
    assert result.status is GateStatus.INVALID_CONTEXT


def test_all_outputs_are_never_execution_authorization() -> None:
    for kind in RequestKind:
        result = gate(kind, entitlement=ELIGIBLE, existing=kind is RequestKind.CONTINUE_TRANSACTION)
        assert result.execution_permitted is False
        assert result.as_dict()["execution_permitted"] is False


def test_precheck_only_is_planning_eligible() -> None:
    precheck = OperationalResult(Decision.ALLOW_PRECHECK)
    assert gate(RequestKind.NEW_HARDENING, operational=precheck, entitlement=ELIGIBLE).status is GateStatus.READY_FOR_PLANNING
