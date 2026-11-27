"""Read-only reconciliation of historical KRN baseline with SG03 policy."""
from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from ..policies.catalog import CONTROLS
from .service import BASELINE, KernelBaselineService


@dataclass(frozen=True)
class PolicyComparison:
    """A comparison does not approve, recommend, or execute a mutation."""

    baseline_id: str
    policy_id: str
    key: str
    baseline_expected: str
    sg03_desired: str
    status: str

    def as_dict(self) -> dict[str, str]:
        return {
            "baseline_id": self.baseline_id,
            "policy_id": self.policy_id,
            "key": self.key,
            "baseline_expected": self.baseline_expected,
            "sg03_desired": self.sg03_desired,
            "status": self.status,
        }


def compare_policies() -> list[PolicyComparison]:
    """Compare the source policies without changing either source."""
    by_key = {control.key: control for control in CONTROLS}
    comparisons: list[PolicyComparison] = []
    for requirement in BASELINE:
        control = by_key.get(requirement.key)
        if control is None:
            continue
        status = (
            "aligned" if control.desired == requirement.desired
            else "policy_conflict_review_required"
        )
        comparisons.append(PolicyComparison(
            baseline_id=requirement.control_id,
            policy_id=control.control_id,
            key=requirement.key,
            baseline_expected=requirement.desired,
            sg03_desired=control.desired,
            status=status,
        ))
    return comparisons


def reconcile(service: KernelBaselineService) -> dict[str, Any]:
    """Produce an unattested report that cannot authorize hardening."""
    runtime = service.evaluate()
    conflicts = [item.as_dict() for item in compare_policies()]
    unresolved = [
        item for item in conflicts
        if item["status"] == "policy_conflict_review_required"
    ]
    return {
        "schema_version": 1,
        "module_id": "03",
        "mode": "audit",
        "source": "local_procfs_read_unattested",
        "execution_authorized": False,
        "changes_performed": False,
        "policy_resolution": (
            "blocked_conflict_review_required" if unresolved else "aligned"
        ),
        "policy_comparisons": conflicts,
        "runtime": runtime,
    }


def main() -> int:
    report = reconcile(KernelBaselineService())
    print(json.dumps(report, sort_keys=True, indent=2))
    summary = report["runtime"]["summary"]
    if report["policy_resolution"] != "aligned":
        return 3
    if any(summary[status] for status in ("FAIL", "ERROR", "INCONCLUSIVE")):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
