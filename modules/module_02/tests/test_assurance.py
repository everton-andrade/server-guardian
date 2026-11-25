"""Assurance never turns permission gaps into a complete integrity claim."""

import pytest

from modules.module_02.assurance import build_assurance, format_assurance


def _snapshot(records, *, complete=True, problems=None):
    return {"schema_version": "0.1", "root": "/etc", "records": records,
            "complete": complete, "problems": problems or [],
            "collected_at": "2026-11-16T00:00:00Z"}


def _file(digest, status="collected"):
    return {"kind": "file", "sha256": digest, "status": status}


def test_partial_has_observed_unchanged_without_full_proof():
    before = _snapshot({"safe": _file("same"), "secret": _file(None, "permission_denied")},
                       complete=False, problems=[{"error": "PermissionError", "path": "/etc/x"}])
    after = _snapshot({"safe": _file("same"), "secret": _file(None, "permission_denied")},
                      complete=False, problems=[{"error": "PermissionError", "path": "/etc/x"}])
    report = build_assurance(before, after)
    assert report["status"] == "PARTIAL"
    assert report["unchanged_observed"] == 1
    assert report["indeterminate_entries"] == 1
    assert report["unreadable_directories_before"] == 1
    assert report["coverage_complete"] is False
    line = format_assurance(report)
    assert "SG02_ASSURANCE=PARTIAL" in line
    assert "/etc/x" not in line


def test_changed_and_created_reported_without_attribution():
    first = _snapshot({"x": _file("a")})
    second = _snapshot({"x": _file("b"), "y": _file("c")})
    report = build_assurance(first, second)
    assert report["status"] == "DRIFT"
    assert report["modified_observed"] == 1
    assert report["created_observed"] == 1
    assert "Attribution" in report["note"]


def test_complete_identical_snapshots_pass():
    a = _snapshot({"x": _file("a")})
    report = build_assurance(a, a)
    assert report["status"] == "PASS"
    assert report["unchanged_observed"] == 1
    assert report["coverage_complete"] is True


def test_incomplete_snapshot_never_proves_creation():
    first = _snapshot({}, complete=False)
    second = _snapshot({"x": _file("a")})
    result = build_assurance(first, second)
    assert result["status"] == "PARTIAL"
    assert result["created_observed"] == 0
    assert result["indeterminate_entries"] == 1


def test_invalid_line_rejected():
    with pytest.raises(ValueError):
        format_assurance({"status": "PASS", "unchanged_observed": -1})


def test_mismatched_root_rejected():
    first = _snapshot({})
    second = _snapshot({})
    second["root"] = "/var"
    with pytest.raises(ValueError):
        build_assurance(first, second)
