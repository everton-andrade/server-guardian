"""No system changes; integration boundary and contract tests."""
from __future__ import annotations

from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools'))
from security_boundaries import (  # noqa: E402
    Principal, authorize, check_agent_unprivileged,
)
from module_contracts import (  # noqa: E402
    INTERFACES, MODULE_OWNERSHIP, check_adapter, verify_core_protocols,
)


@pytest.fixture
def principal() -> Principal:
    return Principal('primary', frozenset({'audit', 'apply', 'rollback'}))


def test_audit_permitted(principal: Principal) -> None:
    assert authorize(principal, 'audit', verified_signature=True,
                     replay_fresh=True).allowed


@pytest.mark.parametrize('operation', [
    'apply', 'rollback', 'backup', 'precheck', 'verify', 'update_agent',
    'sudo', 'audit;rm -rf /', '',
])
def test_all_mutations_denied(principal: Principal, operation: str) -> None:
    assert not authorize(principal, operation, verified_signature=True,
                         replay_fresh=True).allowed


def test_invalid_signature_denied(principal: Principal) -> None:
    assert authorize(principal, 'audit', verified_signature=False,
                     replay_fresh=True).reason == 'unverified_signature'


def test_replay_denied(principal: Principal) -> None:
    assert authorize(principal, 'audit', verified_signature=True,
                     replay_fresh=False).reason == 'replayed_request'


def test_revoked_and_unknown_denied() -> None:
    assert not authorize(None, 'audit', verified_signature=True,
                         replay_fresh=True).allowed
    assert not authorize(Principal('revoked', frozenset({'audit'}), False),
                         'audit', verified_signature=True, replay_fresh=True).allowed


def test_individual_permission_denied() -> None:
    assert not authorize(Principal('restricted', frozenset()),
                         'audit', verified_signature=True, replay_fresh=True).allowed


@pytest.mark.parametrize('uid,euid', [(0, 1000), (1000, 0), (0, 0), (-1, 1000)])
def test_root_or_invalid_uid_denied(uid: int, euid: int) -> None:
    with pytest.raises(PermissionError):
        check_agent_unprivileged(uid, euid)


def test_unprivileged_uid() -> None:
    check_agent_unprivileged(1000, 1000)


def test_core_contracts_unchanged() -> None:
    verify_core_protocols()


def test_unknown_interface_denied() -> None:
    with pytest.raises(ValueError):
        check_adapter('shell', object())


def test_incomplete_adapter_denied() -> None:
    result = check_adapter('control', object())
    assert not result.compliant
    assert result.missing_methods == INTERFACES['control']


def test_complete_read_only_adapter() -> None:
    class Adapter:
        def collect(self, execution_id: object, server_id: object) -> None:
            return None

    assert check_adapter('inventory', Adapter()).compliant


def test_module_ownership_explicit() -> None:
    assert set(MODULE_OWNERSHIP) == {f'{n:02d}' for n in range(1, 8)}
    assert 'audit' not in MODULE_OWNERSHIP['03']
