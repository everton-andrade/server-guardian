"""Module 00 governance tests; no VM, privileged operations or hardening."""
from __future__ import annotations

from dataclasses import replace
import json
import pytest

from sg00_hardening_contract import ContractError, ControlSpec, Phase, StepOutcome
from sg00_control_registry import Registry
from sg00_execution_policy import Decision, Preflight, evaluate


def control(**changes):
    values = {
        "schema_version": 1, "control_id": "SG-03-SYSCTL_01", "module_id": "03",
        "description": "Example control, never executed", "resource": "sysctl.net.example",
        "privilege": "root_broker", "risk": "high", "reversible": True,
        "requires_backup": True, "supported_distributions": ["ubuntu"],
    }
    values.update(changes)
    return values


def registry(*controls):
    body = {"schema_version": 1, "controls": list(controls or (control(),))}
    return Registry.from_bytes(json.dumps(body).encode())


def preflight(**changes):
    values = {
        "control_id": "SG-03-SYSCTL_01", "server_id": "server-001",
        "distribution": "ubuntu", "inventory_verified": True,
        "controller_authorized": True, "approval_verified": True,
        "backup_verified": True, "recovery_verified": True,
        "target_isolated": True, "phase": "apply",
    }
    values.update(changes)
    return Preflight.from_mapping(values)


def test_valid_registry_and_lookup():
    assert registry().lookup("SG-03-SYSCTL_01").risk == "high"


@pytest.mark.parametrize("bad", [
    {"module_id": "04"}, {"schema_version": True}, {"risk": "unknown"},
    {"requires_backup": False}, {"privilege": "sudo bash"},
    {"resource": "../../etc/shadow"}, {"supported_distributions": []},
    {"supported_distributions": ["ubuntu", "ubuntu"]},
])
def test_invalid_control_denied(bad):
    with pytest.raises(ContractError):
        registry(control(**bad))


def test_duplicate_ids_denied():
    with pytest.raises(ContractError):
        registry(control(), control())


def test_duplicate_json_member_denied():
    with pytest.raises(ContractError):
        Registry.from_bytes(b'{"schema_version":1,"schema_version":1,"controls":[]}')


def test_unknown_registry_field_denied():
    with pytest.raises(ContractError):
        registry(dict(control(), secret="not allowed"))


def test_unknown_control_denied():
    assert evaluate(registry(), preflight(control_id="SG-04-SSH_001")).decision == Decision.DENY


@pytest.mark.parametrize("flag,reason", [
    ("inventory_verified", "inventory_unverified"),
    ("controller_authorized", "controller_unauthorized"),
    ("approval_verified", "approval_missing"),
    ("backup_verified", "backup_unverified"),
    ("recovery_verified", "recovery_unverified"),
    ("target_isolated", "target_not_isolated"),
])
def test_missing_guards_deny(flag, reason):
    result = evaluate(registry(), preflight(**{flag: False}))
    assert result.decision == Decision.DENY
    assert reason in result.reasons


def test_precheck_does_not_require_mutation_approval():
    request = preflight(phase="precheck", approval_verified=False,
                        backup_verified=False, recovery_verified=False,
                        target_isolated=False)
    assert evaluate(registry(), request).decision == Decision.ALLOW_PRECHECK


def test_success_does_not_authorize_execution():
    assert evaluate(registry(), preflight()).decision == Decision.ALLOW_PLANNING


def test_unsupported_distribution_denied():
    assert evaluate(registry(), preflight(distribution="debian")).decision == Decision.DENY


def test_irreversible_rollback_denied():
    ctl = control(reversible=False)
    assert "control_not_reversible" in evaluate(registry(ctl), preflight(phase="rollback")).reasons


def test_strict_preflight_types():
    with pytest.raises(ContractError):
        preflight(backup_verified=1)


def test_step_outcome_requires_evidence_reference():
    with pytest.raises(ContractError):
        StepOutcome(Phase.VERIFY, True, "", "ok")


def test_registry_rejects_oversized():
    with pytest.raises(ContractError):
        Registry.from_bytes(b"x" * 256001)


def test_frozen_control():
    from dataclasses import FrozenInstanceError
    c = registry().controls[0]
    with pytest.raises(FrozenInstanceError):
        c.risk = "low"
