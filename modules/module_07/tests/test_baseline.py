"""SG07 offline baseline verification tests."""
from __future__ import annotations

import json
from pathlib import Path
from uuid import uuid4

import pytest

from modules.module_07.baseline import (
    BaselineError, build_baseline, compare, save_baseline, verify_files,
)


def _sample(tmp_path: Path) -> tuple[Path, Path]:
    report = tmp_path / "report.dat"
    log = tmp_path / "lynis.log"
    report.write_text("lynis_version=3.1.0\nhardening_index=64\n"
                      "warning[]=SSH-7408|example\n", encoding="utf-8")
    log.write_text("Original Lynis log\n", encoding="utf-8")
    return report, log


def test_baseline_hash_and_immutability(tmp_path: Path) -> None:
    report, log = _sample(tmp_path)
    result = build_baseline(report, log, str(uuid4()))
    assert result["lynis"]["hardening_index"] == 64
    assert verify_files(result, report, log)
    save_baseline(result, tmp_path / "baseline")
    assert json.loads((tmp_path / "baseline" / "baseline.json").read_text())
    with pytest.raises(BaselineError):
        save_baseline(result, tmp_path / "baseline")
    log.write_text("Tampered\n", encoding="utf-8")
    assert not verify_files(result, report, log)


def test_incomplete_and_regression(tmp_path: Path) -> None:
    report, log = _sample(tmp_path)
    server_id = str(uuid4())
    before = build_baseline(report, log, server_id)
    report.write_text("lynis_version=3.1.0\nhardening_index=85\n"
                      "warning[]=SSH-7408|example\nwarning[]=NEW-1|bad\n")
    after = build_baseline(report, log, server_id)
    diff = compare(before, after)
    assert diff["hardening_index_delta"] == 21
    assert diff["regression_status"] == "DETECTED"
    report.write_text("lynis_version=3.1.0\n")
    invalid = build_baseline(report, log, server_id)
    assert invalid["coverage"]["status"] == "INCOMPLETE"


def test_cross_machine_rejected(tmp_path: Path) -> None:
    report, log = _sample(tmp_path)
    left = build_baseline(report, log, str(uuid4()))
    right = build_baseline(report, log, str(uuid4()))
    with pytest.raises(BaselineError):
        compare(left, right)


def test_suppression_never_hides_regression() -> None:
    from datetime import datetime, timezone
    from modules.module_07.baseline import apply_suppressions

    comparison = {"regression_status": "DETECTED", "new_warnings": ["SSH-1"]}
    decision = [{"warning": "SSH-1", "approver": "client-security",
                 "reason": "Temporarily accepted", "expires_at": "2030-01-01T00:00:00Z"}]
    output = apply_suppressions(
        comparison, decision, datetime(2026, 11, 16, tzinfo=timezone.utc)
    )
    assert output["regression_status"] == "DETECTED"
    assert output["notifications"][0]["notification"] == "SUPPRESSED"
    assert comparison == {"regression_status": "DETECTED", "new_warnings": ["SSH-1"]}
