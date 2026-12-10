"""Kernel baseline unit tests using fixtures only: never mutate /proc/sys."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from modules.module_03.kernel_baseline.service import (
    BASELINE, KernelBaselineService,
)


def _make_proc(root: Path, mismatch: str | None = None) -> None:
    for item in BASELINE:
        target = root.joinpath(*item.key.split("."))
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            (mismatch if item.control_id == "KRN-003" and mismatch is not None
             else item.desired) + "\n",
            encoding="ascii",
        )


def test_all_six_pass(tmp_path: Path) -> None:
    _make_proc(tmp_path)
    result = KernelBaselineService(proc_root=tmp_path).evaluate()
    assert result["summary"] == {
        "PASS": 6, "FAIL": 0, "INCONCLUSIVE": 0, "ERROR": 0
    }
    assert result["execution_authorized"] is False
    assert result["changes_performed"] is False
    assert result["post_reboot_verified"] is False
    assert all(c["persistence"] == "NOT_VERIFIED" for c in result["controls"])


def test_mismatch_is_not_success(tmp_path: Path) -> None:
    _make_proc(tmp_path, mismatch="0")
    result = KernelBaselineService(proc_root=tmp_path).evaluate()
    assert result["summary"]["FAIL"] == 1
    assert result["summary"]["PASS"] == 5


def test_missing_is_inconclusive(tmp_path: Path) -> None:
    _make_proc(tmp_path)
    (tmp_path / "kernel" / "dmesg_restrict").unlink()
    result = KernelBaselineService(proc_root=tmp_path).evaluate()
    assert result["summary"]["INCONCLUSIVE"] == 1


def test_symlink_is_error(tmp_path: Path) -> None:
    _make_proc(tmp_path)
    target = tmp_path / "kernel" / "dmesg_restrict"
    target.unlink()
    target.symlink_to(tmp_path / "kernel" / "kptr_restrict")
    result = KernelBaselineService(proc_root=tmp_path).evaluate()
    assert result["summary"]["ERROR"] == 1


def test_permission_denied_is_inconclusive() -> None:
    def denied(key: str, root: Path) -> dict[str, str | None]:
        return {"status": "permission_denied", "value": None}

    result = KernelBaselineService(reader=denied).evaluate()
    assert result["summary"]["INCONCLUSIVE"] == 6


def test_invalid_value_is_error() -> None:
    def invalid(key: str, root: Path) -> dict[str, str | None]:
        return {"status": "collected", "value": "surprise"}

    result = KernelBaselineService(reader=invalid).evaluate()
    assert result["summary"]["ERROR"] == 6


def test_cli_nonzero_for_mismatch(tmp_path: Path) -> None:
    _make_proc(tmp_path, mismatch="0")
    result = subprocess.run(
        [sys.executable, "-m", "modules.module_03.kernel_baseline",
         "--proc-root", str(tmp_path)],
        capture_output=True, text=True, check=False,
    )
    assert result.returncode == 1
    assert json.loads(result.stdout)["summary"]["FAIL"] == 1


def test_cli_ok(tmp_path: Path) -> None:
    _make_proc(tmp_path)
    result = subprocess.run(
        [sys.executable, "-m", "modules.module_03.kernel_baseline",
         "--proc-root", str(tmp_path)],
        capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0
    assert json.loads(result.stdout)["summary"]["PASS"] == 6
