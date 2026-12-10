"""Privilege mode and coverage regression tests."""

import pytest

from modules.module_02.access_validation import (
    evaluate,
    format_result,
    validate_access,
)


def _manifest(complete=True, records=None, problems=None):
    return {
        "schema_version": "0.1",
        "root": "/etc",
        "collected_at": "2026-11-16T00:00:00Z",
        "records": records if records is not None else {},
        "problems": problems if problems is not None else [],
        "complete": complete,
        "truncated": False,
    }


@pytest.mark.parametrize("mode,uid", [("standard", 1000), ("privileged", 0)])
def test_valid_privilege_modes(mode, uid):
    validate_access(mode, uid)


@pytest.mark.parametrize("mode,uid", [
    ("standard", 0), ("privileged", 1000), ("unknown", 1000),
])
def test_reject_mismatched_privilege_modes(mode, uid):
    with pytest.raises((ValueError, PermissionError)):
        validate_access(mode, uid)


def test_empty_complete_manifest_is_pass():
    result = evaluate(_manifest(), _manifest())
    assert result["status"] == "PASS"
    assert "mode=privileged" in format_result("privileged", result)


def test_missing_directory_access_is_partial():
    problem = [{"path": "/etc/private", "error": "PermissionError"}]
    report = evaluate(_manifest(False, problems=problem),
                      _manifest(False, problems=problem))
    assert report["status"] == "PARTIAL"
    assert report["walk_errors_before"] == 1


def test_changed_file_is_drift():
    first = {"x": {"kind": "file", "status": "collected", "sha256": "a"}}
    second = {"x": {"kind": "file", "status": "collected", "sha256": "b"}}
    report = evaluate(_manifest(records=first), _manifest(records=second))
    assert report["status"] == "DRIFT"
    assert report["modified"] == 1


def test_reject_negative_or_boolean_counter():
    report = evaluate(_manifest(), _manifest())
    report["unchanged"] = True
    with pytest.raises(ValueError):
        format_result("standard", report)
