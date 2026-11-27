"""Module 00 stage 13: deny-by-default policy; NO privilege escalation.

This module intentionally offers NO command execution, sudo or mutation API.
Future privileged adapters must be separately reviewed and approved.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import FrozenSet


READ_ONLY_OPERATIONS = frozenset({'audit'})
KNOWN_OPERATIONS = frozenset({
    'audit', 'precheck', 'backup', 'apply', 'verify', 'rollback', 'update_agent',
})


@dataclass(frozen=True)
class Principal:
    controller_id: str
    permissions: FrozenSet[str]
    active: bool = True

    def __post_init__(self) -> None:
        if not isinstance(self.controller_id, str) or not self.controller_id.strip():
            raise ValueError('Missing Controller identity')
        if not isinstance(self.permissions, frozenset):
            raise TypeError('Permissions must be a frozen set')
        if any(not isinstance(item, str) for item in self.permissions):
            raise ValueError('Invalid permission')


@dataclass(frozen=True)
class Decision:
    allowed: bool
    reason: str


def authorize(principal: Principal | None, operation: str, *,
              verified_signature: bool, replay_fresh: bool,
              lab_read_only: bool = True) -> Decision:
    """Explicitly permit only a signed, fresh, read-only audit request.

    This policy is a *testable boundary*, not a replacement for Agent-side
    cryptographic verification or persistent authorization checks.
    """
    if principal is None or not principal.active:
        return Decision(False, 'unknown_or_revoked_controller')
    if not verified_signature:
        return Decision(False, 'unverified_signature')
    if not replay_fresh:
        return Decision(False, 'replayed_request')
    if not isinstance(operation, str) or operation not in KNOWN_OPERATIONS:
        return Decision(False, 'unknown_operation')
    if not lab_read_only or operation not in READ_ONLY_OPERATIONS:
        return Decision(False, 'privileged_operation_disabled')
    if operation not in principal.permissions:
        return Decision(False, 'permission_denied')
    return Decision(True, 'authorized_read_only_audit')


def check_agent_unprivileged(uid: int, euid: int) -> None:
    """Fail closed when the lab Agent is running with root privileges."""
    if (not isinstance(uid, int) or isinstance(uid, bool)
            or not isinstance(euid, int) or isinstance(euid, bool)
            or uid <= 0 or euid <= 0):
        raise PermissionError('Agent must run without root privileges')
