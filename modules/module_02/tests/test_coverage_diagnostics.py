"""Targeted negative tests for accurate coverage diagnostics."""

import pytest

from modules.module_02.coverage_diagnostics import format_coverage, summarize_coverage


def test_empty_snapshot() -> None:
    report = summarize_coverage({"records": {}, "problems": [], "complete": True})
    assert report["entries"] == 0
    assert report["complete"] is True


def test_partial_reasons_reported_without_paths() -> None:
    snapshot = {
        "records": {
            "secret": {"status": "permission_denied"},
            "large": {"status": "oversized"},
            "changed": {"status": "changed_during_scan"},
            "ok": {"status": "collected"},
        },
        "problems": [{"path": "/etc/private", "error": "PermissionError"}],
        "complete": False,
        "truncated": False,
    }
    report = summarize_coverage(snapshot)
    assert report["inaccessible"] == 1
    assert report["oversized"] == 1
    assert report["changed_during_scan"] == 1
    assert report["walk_errors"] == 1
    line = format_coverage("before", snapshot)
    assert "inaccessible=1" in line
    assert "/etc/private" not in line
    assert "secret" not in line


def test_bad_snapshot_fails_closed() -> None:
    with pytest.raises(ValueError):
        summarize_coverage({"records": None, "problems": []})


def test_bad_label_is_rejected() -> None:
    with pytest.raises(ValueError):
        format_coverage("untrusted", {"records": {}, "problems": []})


def test_malformed_entries_counted() -> None:
    report = summarize_coverage({"records": {"x": None}, "problems": [None]})
    assert report["other_statuses"] == 1
    assert report["walk_error_kinds"] == {"invalid_problem": 1}
