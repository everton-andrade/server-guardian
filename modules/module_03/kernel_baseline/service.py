"""Six bounded kernel checks; no privileged operations, no persistent writes."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from ..detectors.sysctl import read_value


@dataclass(frozen=True)
class KernelRequirement:
    control_id: str
    key: str
    desired: str


# KPTR=1 is the confirmed initial policy of the evaluated VM, not a
# replacement for SG03's existing SG-03-KPTR policy (which requires 2).
BASELINE: tuple[KernelRequirement, ...] = (
    KernelRequirement("KRN-001", "kernel.randomize_va_space", "2"),
    KernelRequirement("KRN-002", "kernel.kptr_restrict", "1"),
    KernelRequirement("KRN-003", "kernel.dmesg_restrict", "1"),
    KernelRequirement("KRN-004", "fs.protected_hardlinks", "1"),
    KernelRequirement("KRN-005", "fs.protected_symlinks", "1"),
    KernelRequirement("KRN-006", "kernel.yama.ptrace_scope", "1"),
)

_STATUSES = {"collected", "unavailable", "permission_denied", "error"}
Reader = Callable[[str, Path], dict[str, str | None]]


@dataclass(frozen=True)
class KernelBaselineService:
    """Evaluate kernel state. Does not assert persistence or signatures."""

    proc_root: Path = Path("/proc/sys")
    reader: Reader = read_value

    def evaluate(self) -> dict[str, Any]:
        controls: list[dict[str, str | None]] = []
        for requirement in BASELINE:
            try:
                observation = self.reader(requirement.key, self.proc_root)
                state, actual = self._classify(observation, requirement.desired)
            except (OSError, UnicodeError, ValueError, TypeError):
                state, actual = "ERROR", None
            controls.append({
                "control_id": requirement.control_id,
                "key": requirement.key,
                "expected": requirement.desired,
                "observed": actual,
                "status": state,
                "persistence": "NOT_VERIFIED",
            })
        counts = {
            state: sum(c["status"] == state for c in controls)
            for state in ("PASS", "FAIL", "INCONCLUSIVE", "ERROR")
        }
        return {
            "schema_version": 1,
            "module_id": "03",
            "assessment": "kernel_runtime_baseline",
            "source": "local_procfs_read_unattested",
            "policy_profile": "krn_initial_six_v1",
            "existing_sg03_kptr_policy_conflict": True,
            "execution_authorized": False,
            "changes_performed": False,
            "post_reboot_verified": False,
            "controls": controls,
            "summary": counts,
        }

    @staticmethod
    def _classify(
        observation: dict[str, str | None], desired: str
    ) -> tuple[str, str | None]:
        if not isinstance(observation, dict):
            return "ERROR", None
        status = observation.get("status")
        value = observation.get("value")
        if status not in _STATUSES:
            return "ERROR", None
        if status != "collected":
            return ("INCONCLUSIVE" if status in {
                "unavailable", "permission_denied"
            } else "ERROR"), None
        if not isinstance(value, str) or value not in {"0", "1", "2"}:
            return "ERROR", None
        return ("PASS" if value == desired else "FAIL"), value
