"""Acceptance tests for the offline archive review."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

import pytest

from modules.module_07.history import verify_export
from modules.module_07.operator import _replay
from modules.module_07.review import ReviewError, review_archives
from modules.module_07.review_cli import main


def _fixture(tmp_path: Path) -> Path:
    location = tmp_path / "replay"
    _replay(Path(__file__).parent / "fixtures", location, str(uuid4()))
    return location


def test_review_exports_and_never_hides_regression(tmp_path: Path) -> None:
    root = _fixture(tmp_path)
    result = review_archives(root / "before", root / "after", tmp_path, "review1")
    assert result["regression_status"] == "DETECTED"
    assert result["remote_authenticity"] == "NOT_VERIFIED"
    assert verify_export(tmp_path / "review1")
    review = json.loads((tmp_path / "review1" / "audit.json").read_text())
    assert review["benchmark"]["hardening_index_delta"] == 20
    assert review["quality"]["quality_status"] == "INCONCLUSIVE"


def test_existing_review_refuses_overwrite(tmp_path: Path) -> None:
    root = _fixture(tmp_path)
    review_archives(root / "before", root / "after", tmp_path, "review1")
    original = (tmp_path / "review1" / "audit.json").read_bytes()
    with pytest.raises(ValueError):
        review_archives(root / "before", root / "after", tmp_path, "review1")
    assert (tmp_path / "review1" / "audit.json").read_bytes() == original


def test_tampered_archive_is_rejected(tmp_path: Path) -> None:
    root = _fixture(tmp_path)
    (root / "after" / "report_dat.original").write_bytes(b"tampered")
    with pytest.raises(ReviewError, match="after_archive_integrity_failed"):
        review_archives(root / "before", root / "after", tmp_path, "review1")
    assert not (tmp_path / "review1").exists()


def test_expired_suppression_does_not_silence(tmp_path: Path) -> None:
    root = _fixture(tmp_path)
    after = json.loads((root / "after" / "baseline.json").read_text())
    warning = "SSH-7408|root login permitted"
    policy = tmp_path / "policy.json"
    now = datetime(2026, 11, 17, tzinfo=timezone.utc)
    policy.write_text(json.dumps({"schema_version": "sg07-suppressions-1", "suppressions": [
        {"warning": warning, "approver": "client", "reason": "accepted", "expires_at":
         (now - timedelta(days=1)).isoformat()}
    ]}))
    result = review_archives(root / "before", root / "after", tmp_path, "review1", policy, now)
    assert result["suppressed_notifications"] == 0
    assert result["regression_status"] == "DETECTED"


def test_valid_suppression_only_annotations(tmp_path: Path) -> None:
    root = _fixture(tmp_path)
    after = json.loads((root / "after" / "baseline.json").read_text())
    warning = "SSH-7408|root login permitted"
    policy = tmp_path / "policy.json"
    now = datetime(2026, 11, 17, tzinfo=timezone.utc)
    policy.write_text(json.dumps({"schema_version": "sg07-suppressions-1", "suppressions": [
        {"warning": warning, "approver": "client", "reason": "temporary exception", "expires_at":
         (now + timedelta(days=7)).isoformat()}
    ]}))
    result = review_archives(root / "before", root / "after", tmp_path, "review1", policy, now)
    assert result["suppressed_notifications"] == 1
    document = json.loads((tmp_path / "review1" / "audit.json").read_text())
    assert warning in document["benchmark"]["new_warnings"]
    assert document["benchmark"]["regression_status"] == "DETECTED"


def test_invalid_policy_rejected(tmp_path: Path) -> None:
    root = _fixture(tmp_path)
    policy = tmp_path / "policy.json"
    policy.write_text('{"schema_version":"wrong","suppressions":[]}')
    with pytest.raises(ReviewError, match="unsupported_suppression_schema"):
        review_archives(root / "before", root / "after", tmp_path, "review1", policy)


def test_cross_machine_rejected(tmp_path: Path) -> None:
    first = _fixture(tmp_path)
    second = tmp_path / "second"
    _replay(Path(__file__).parent / "fixtures", second, str(uuid4()))
    with pytest.raises(ValueError, match="cross_server_comparison_denied"):
        review_archives(first / "before", second / "after", tmp_path, "review1")


def test_cli_bad_archive_returns_nonzero(tmp_path: Path, capsys: object) -> None:
    code = main(["--before", str(tmp_path / "none"), "--after", str(tmp_path / "none"),
                 "--output-root", str(tmp_path), "--review-id", "review1"])
    assert code == 2
    assert not (tmp_path / "review1").exists()


def test_symlink_policy_is_rejected(tmp_path: Path) -> None:
    root = _fixture(tmp_path)
    original = tmp_path / "real-policy"
    original.write_text('{"schema_version":"sg07-suppressions-1","suppressions":[]}')
    (tmp_path / "policy-link").symlink_to(original)
    with pytest.raises(ReviewError, match="unsafe_or_invalid_json"):
        review_archives(root / "before", root / "after", tmp_path, "review1",
                        tmp_path / "policy-link")
