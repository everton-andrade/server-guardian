"""Offline security and regression cases for SG07 audit-quality gate."""
from __future__ import annotations

from copy import deepcopy
from uuid import uuid4

import pytest

from modules.module_07.audit_quality import AuditQualityError, assess_comparison


def _pair():
    identifier = str(uuid4())
    base = {
        "server_id": identifier,
        "collected_at": "2026-11-16T10:00:00+00:00",
        "lynis": {
            "lynis_version": "3.1.2", "hardening_index": 60,
            "warnings": ["FIRE-1"], "suggestions": ["SSH-1"],
            "tests_executed": ["FIRE-1", "SSH-1"], "tests_skipped": [],
            "problems": [],
        },
        "coverage": {"status": "COMPLETE", "reasons": []},
        "execution": {"status": "completed", "authorized": True, "signed": True},
    }
    after = deepcopy(base)
    after["collected_at"] = "2026-11-17T10:00:00Z"
    after["lynis"]["hardening_index"] = 80
    after["lynis"]["warnings"] = ["SSH-ROOT"]
    return base, after


def test_clean_data_quality_does_not_authenticate():
    before, after = _pair()
    result = assess_comparison(before, after)
    assert result["quality_status"] == "SUFFICIENT"
    assert result["authenticity"] == "NOT_VERIFIED_BY_THIS_COMPONENT"
    assert result["comparison"]["regression_status"] == "DETECTED"
    assert result["comparison"]["hardening_index_delta"] == 20


def test_no_attestation_does_not_claim_quality():
    before, after = _pair()
    before.pop("execution")
    result = assess_comparison(before, after)
    assert result["quality_status"] == "INCONCLUSIVE"
    assert "before:execution_attestation_absent" in result["issues"]


def test_unsigned_execution_is_inconclusive():
    before, after = _pair()
    after["execution"]["signed"] = False
    assert "after:signature_unverified" in assess_comparison(before, after)["issues"]


def test_failed_execution_is_inconclusive():
    before, after = _pair()
    after["execution"]["status"] = "timeout"
    assert "after:execution_not_confirmed_complete" in assess_comparison(before, after)["issues"]


def test_version_change_flags_comparison():
    before, after = _pair()
    after["lynis"]["lynis_version"] = "3.2.0"
    result = assess_comparison(before, after)
    assert not result["descriptive_comparison_available"]
    assert "lynis_version_changed" in result["issues"]


def test_missing_index_is_preserved_not_fabricated():
    before, after = _pair()
    after["lynis"]["hardening_index"] = None
    after["lynis"]["problems"] = ["hardening_index_missing_or_invalid"]
    result = assess_comparison(before, after)
    assert result["comparison"]["hardening_index_delta"] is None
    assert result["quality_status"] == "INCONCLUSIVE"


def test_missing_timestamp():
    before, after = _pair()
    before.pop("collected_at")
    assert "collection_timestamp_missing" in assess_comparison(before, after)["issues"]


def test_reverse_chronology():
    before, after = _pair()
    after["collected_at"] = before["collected_at"]
    assert "collection_chronology_invalid" in assess_comparison(before, after)["issues"]


def test_naive_timestamp_rejected():
    before, after = _pair()
    after["collected_at"] = "2026-11-18T10:00:00"
    with pytest.raises(AuditQualityError, match="timezone_aware"):
        assess_comparison(before, after)


def test_cross_machine_rejected():
    before, after = _pair()
    after["server_id"] = str(uuid4())
    with pytest.raises(AuditQualityError, match="cross_server"):
        assess_comparison(before, after)


def test_coverage_lost_and_unknown():
    before, after = _pair()
    after["lynis"]["tests_executed"] = ["SSH-1"]
    after["coverage"] = {"status": "INCOMPLETE", "reasons": ["permissions"]}
    result = assess_comparison(before, after)
    assert result["comparison"]["regression_status"] == "DETECTED"
    assert "after:coverage:permissions" in result["issues"]


def test_invalid_parser_metadata_fail_closed():
    before, after = _pair()
    before["lynis"]["problems"] = "invalid"
    with pytest.raises(AuditQualityError, match="invalid_parser_problems"):
        assess_comparison(before, after)


def test_invalid_index_fail_closed():
    before, after = _pair()
    after["lynis"]["hardening_index"] = True
    with pytest.raises(AuditQualityError, match="invalid_hardening_index"):
        assess_comparison(before, after)


def test_missing_coverage_is_inconclusive():
    before, after = _pair()
    after.pop("coverage")
    assert "after:coverage_not_confirmed_complete" in assess_comparison(before, after)["issues"]
