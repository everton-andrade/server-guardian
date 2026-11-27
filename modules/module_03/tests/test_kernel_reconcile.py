"""Policy reconciliation is explicit and has no write path."""
from __future__ import annotations

from pathlib import Path

from modules.module_03.kernel_baseline.reconcile import (
    compare_policies,
    reconcile,
)
from modules.module_03.kernel_baseline.service import KernelBaselineService


def test_kptr_conflict_is_not_silenced() -> None:
    matches = [c for c in compare_policies() if c.key == "kernel.kptr_restrict"]
    assert len(matches) == 1
    assert matches[0].baseline_expected == "1"
    assert matches[0].sg03_desired == "2"
    assert matches[0].status == "policy_conflict_review_required"


def test_no_mutation_or_authorization(tmp_path: Path) -> None:
    report = reconcile(KernelBaselineService(proc_root=tmp_path))
    assert report["execution_authorized"] is False
    assert report["changes_performed"] is False
    assert report["policy_resolution"] == "blocked_conflict_review_required"
    assert report["runtime"]["summary"]["INCONCLUSIVE"] == 6
    assert list(tmp_path.iterdir()) == []


def test_unknown_policy_is_not_fabricated() -> None:
    values = compare_policies()
    assert {value.key for value in values} == {
        "kernel.kptr_restrict", "kernel.dmesg_restrict",
        "kernel.yama.ptrace_scope",
    }
