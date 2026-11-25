"""Fail-closed preflight policy for future hardening operations.

This is a declaration validator, NOT an authorization token or privileged executor.
Actual identity, signatures, nonce, peer identity and write transaction MUST be
verified independently by the Agent and root-only broker.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any, Mapping

from sg00_control_registry import Registry
from sg00_hardening_contract import ContractError, ControlSpec


class Decision(str, Enum):
    ALLOW_PRECHECK = "allow_precheck"
    ALLOW_PLANNING = "allow_planning"
    DENY = "deny"


@dataclass(frozen=True)
class Preflight:
    control_id: str
    server_id: str
    distribution: str
    inventory_verified: bool
    controller_authorized: bool
    approval_verified: bool
    backup_verified: bool
    recovery_verified: bool
    target_isolated: bool
    phase: str

    @classmethod
    def from_mapping(cls, data: Mapping[str, Any]) -> Preflight:
        if not isinstance(data, dict) or set(data) != set(cls.__dataclass_fields__):
            raise ContractError("Invalid preflight fields")
        for key in ("inventory_verified", "controller_authorized", "approval_verified",
                    "backup_verified", "recovery_verified", "target_isolated"):
            if type(data[key]) is not bool:
                raise ContractError(f"Invalid {key}")
        for key in ("control_id", "server_id", "distribution", "phase"):
            if type(data[key]) is not str or not data[key] or len(data[key]) > 128:
                raise ContractError(f"Invalid {key}")
        return cls(**data)


@dataclass(frozen=True)
class PolicyResult:
    decision: Decision
    reasons: tuple[str, ...]
    control: ControlSpec | None

    @property
    def approved(self) -> bool:
        return self.decision != Decision.DENY


def evaluate(registry: Registry, request: Preflight) -> PolicyResult:
    """No side effects. Even successful decisions NEVER authorize actual apply."""
    try:
        control = registry.lookup(request.control_id)
    except ContractError:
        return PolicyResult(Decision.DENY, ("control_unregistered",), None)
    reasons: list[str] = []
    if not request.server_id or request.distribution not in control.supported_distributions:
        reasons.append("unsupported_target")
    if not request.inventory_verified:
        reasons.append("inventory_unverified")
    if not request.controller_authorized:
        reasons.append("controller_unauthorized")
    if request.phase not in {"precheck", "backup", "apply", "verify", "rollback"}:
        reasons.append("unknown_phase")
    if request.phase != "precheck":
        if not request.approval_verified:
            reasons.append("approval_missing")
        if not request.recovery_verified:
            reasons.append("recovery_unverified")
        if not request.target_isolated:
            reasons.append("target_not_isolated")
    if request.phase in {"apply", "verify"} and control.requires_backup and not request.backup_verified:
        reasons.append("backup_unverified")
    if request.phase == "rollback" and not control.reversible:
        reasons.append("control_not_reversible")
    if reasons:
        return PolicyResult(Decision.DENY, tuple(reasons), control)
    if request.phase == "precheck":
        return PolicyResult(Decision.ALLOW_PRECHECK, (), control)
    # Intentional: no ability to approve actual mutations until an audited
    # adapter, authorization binding and privileged broker policy are integrated.
    return PolicyResult(Decision.ALLOW_PLANNING, (), control)
