"""SG03 kernel-pointer hardening request: planning only, never executable."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Mapping


@dataclass(frozen=True)
class OperationProposal:
    """Untrusted descriptive proposal; not an authorization or broker payload."""

    schema_version: int
    control_id: str
    module_id: str
    sysctl_key: str
    observed_value: str
    desired_value: str
    host_distribution: str
    host_version: str
    operation: str
    risk: str
    prerequisites: tuple[str, ...]
    broker_operation_defined: bool
    execution_authorized: bool
    mutation_performed: bool

    def as_json_document(self) -> dict[str, Any]:
        """Serialize with explicit non-authorization indicators."""
        result = asdict(self)
        result["prerequisites"] = list(self.prerequisites)
        return result


def propose_kptr(plan: Mapping[str, Any]) -> OperationProposal:
    """Validate the read-only report and describe a future operation.

    This function deliberately never imports or invokes privileged components.
    """
    if not isinstance(plan, dict):
        raise ValueError("Expected a planning report")
    if plan.get("module_id") != "03" or plan.get("phase") != "diagnostic_only":
        raise ValueError("Not an SG03 diagnostic")
    if plan.get("execution_authorized") is not False:
        raise ValueError("Unexpected execution authorization")
    if plan.get("changes_performed") is not False:
        raise ValueError("Non-pristine diagnostic")
    inventory = plan.get("inventory")
    if not isinstance(inventory, dict):
        raise ValueError("Missing inventory")
    if inventory.get("distribution") != "ubuntu":
        raise ValueError("Target must be Ubuntu")
    if inventory.get("version") != "22.04":
        raise ValueError("Target must be Ubuntu 22.04")
    if inventory.get("supported_target") is not True:
        raise ValueError("Inventory unsupported or not verified")
    controls = plan.get("controls")
    if not isinstance(controls, list):
        raise ValueError("Invalid controls")
    matches = [item for item in controls if isinstance(item, dict)
               and item.get("control_id") == "SG-03-KPTR"]
    if len(matches) != 1:
        raise ValueError("Missing or duplicate KPTR control")
    control = matches[0]
    if (control.get("key") != "kernel.kptr_restrict"
            or control.get("desired") != "2"
            or control.get("risk") != "low"):
        raise ValueError("Unexpected KPTR policy")
    observed = control.get("observed")
    if not isinstance(observed, dict) or observed.get("status") != "collected":
        raise ValueError("Uncollected KPTR value")
    value = observed.get("value")
    if value not in ("0", "1", "2"):
        raise ValueError("Unknown KPTR state")
    if control.get("verdict") not in ("deviation", "pass"):
        raise ValueError("Applicability not established")
    if control.get("applicability") != "applicable":
        raise ValueError("Applicability review required")
    return OperationProposal(
        schema_version=1,
        control_id="SG-03-KPTR",
        module_id="03",
        sysctl_key="kernel.kptr_restrict",
        observed_value=value,
        desired_value="2",
        host_distribution="ubuntu",
        host_version="22.04",
        operation="proposed_sysctl_change_not_registered",
        risk="low",
        prerequisites=(
            "signed SG02 inventory verification at Module 00 trust boundary",
            "SG00 registration of explicit sysctl operation",
            "Agent and broker authorization with signature and replay defenses",
            "capture current runtime and persistent configuration",
            "transactional backup, verification, rollback and signed receipts",
            "operator approval of the exact server and parameter",
        ),
        broker_operation_defined=False,
        execution_authorized=False,
        mutation_performed=False,
    )
