"""Pure applicability and comparison planner."""
from __future__ import annotations

from typing import Any, Mapping

from ..policies.catalog import CONTROLS, Control


def applicability(control: Control, inventory: Mapping[str, str | bool]) -> str:
    if inventory["distribution"] not in control.supported_distributions:
        return "unsupported"
    if inventory["supported_target"] is not True:
        return "review_required"
    if control.requirement != "general":
        return "review_required"
    return "applicable"


def evaluate(control: Control, observed: Mapping[str, str | None],
             inventory: Mapping[str, str | bool]) -> dict[str, Any]:
    scope = applicability(control, inventory)
    status = observed["status"]
    current = observed["value"]
    if status != "collected":
        verdict = status
    elif scope != "applicable":
        verdict = scope
    elif current == control.desired:
        verdict = "pass"
    else:
        verdict = "deviation"
    return {
        "control_id": control.control_id,
        "description": control.description,
        "rationale": control.rationale,
        "key": control.key,
        "risk": control.risk,
        "requirement": control.requirement,
        "supported_distributions": list(control.supported_distributions),
        "observed": dict(observed),
        "desired": control.desired,
        "applicability": scope,
        "verdict": verdict,
        "preconditions": ["verified SG02 inventory", "independent applicability review"],
        "application": "sg-controls plan/execute" if control.executable else "not_implemented",
        "verification": "read current sysctl after separately authorized operation",
        "rollback": ("sg-controls rollback or local recover using saved original value"
                     if control.executable else "restore original value via Module 00 transaction (future block)"),
    }


def create_plan(inventory: Mapping[str, str | bool],
                observations: Mapping[str, Mapping[str, str | None]]) -> dict[str, Any]:
    controls = [evaluate(control, observations[control.key], inventory) for control in CONTROLS]
    return {
        "schema_version": "0.1",
        "module_id": "03",
        "phase": "diagnostic_only",
        "execution_authorized": False,
        "changes_performed": False,
        "inventory": dict(inventory),
        "controls": controls,
        "summary": {state: sum(item["verdict"] == state for item in controls)
                    for state in sorted({item["verdict"] for item in controls})},
    }
