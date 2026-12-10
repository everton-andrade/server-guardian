"""Negative and acceptance tests for confidence of before/after comparisons."""

from pathlib import Path

from modules.module_02.comparison import compare_manifests
from modules.module_02.homologation import _coverage, _fixture_comparison


def _manifest(records: dict, complete: bool = True) -> dict:
    return {"schema_version": "0.1", "root": "/etc", "records": records,
            "complete": complete, "collected_at": "2026-01-01T00:00:00Z"}


def _file(value: str) -> dict:
    return {"kind": "file", "sha256": value, "status": "collected"}


def test_fixture_has_expected_differences() -> None:
    assert _fixture_comparison()


def test_missing_before_scan_never_claims_created() -> None:
    before = _manifest({}, complete=False)
    after = _manifest({"x": _file("a")})
    result = compare_manifests(before, after)
    assert result["changes"]["created"] == []
    assert result["changes"]["indeterminate"] == ["x"]


def test_complete_scans_can_prove_creation() -> None:
    result = compare_manifests(_manifest({}), _manifest({"x": _file("a")}))
    assert result["changes"]["created"] == ["x"]


def test_partial_coverage_never_presents_complete() -> None:
    assert _coverage(_manifest({}, False), _manifest({})) == "PARTIAL"


def test_detect_drift_without_attribution() -> None:
    assert _coverage(_manifest({"x": _file("a")}), _manifest({"x": _file("b")})) == "DRIFT"


def test_equal_snapshots_are_complete() -> None:
    item = {"x": _file("a")}
    assert _coverage(_manifest(item), _manifest(item)) == "COMPLETE"


def test_inaccessible_entry_is_inconclusive() -> None:
    result = compare_manifests(
        _manifest({"x": {"status": "permission_denied"}}, False),
        _manifest({"x": _file("a")}),
    )
    assert result["changes"]["indeterminate"] == ["x"]
