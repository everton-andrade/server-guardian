"""SG08 release-boundary acceptance tests; no real privileged operations."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pytest

from modules.module_08.adapters import EntitlementStatus, validate_entitlement
from modules.module_08.crypto.verifier import verify_license
from modules.module_08.revocation import RevocationStatus, check_revocation
from modules.module_08.tests.test_controller_adapter import (
    _INSTALL,
    _check,
    _json,
    artifacts,
)


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        ({}, EntitlementStatus.ELIGIBLE),
        ({"activation_document": None}, EntitlementStatus.ACTIVATION_REQUIRED),
        ({"revocation_document": None}, EntitlementStatus.REVOCATION_UNKNOWN),
        ({"installation_id": "sg08-" + "c" * 32}, EntitlementStatus.INSTALLATION_MISMATCH),
        ({"operation": "inventory"}, EntitlementStatus.FEATURE_NOT_LICENSED),
        ({"operation": "not-an-operation"}, EntitlementStatus.INVALID_REQUEST),
        ({"operation": "rollback"}, EntitlementStatus.INVALID_REQUEST),
        ({"registered_server_ids": ["server-b", "server-c"]}, EntitlementStatus.SERVER_LIMIT_EXCEEDED),
        ({"now": datetime(2025, 12, 31, tzinfo=timezone.utc)}, EntitlementStatus.NOT_YET_VALID),
        ({"now": datetime(2027, 1, 1, tzinfo=timezone.utc)}, EntitlementStatus.EXPIRED),
        ({"now": datetime(2026, 6, 1)}, EntitlementStatus.INVALID_REQUEST),
    ],
)
def test_entitlement_release_matrix(
    artifacts: Any,
    changes: dict[str, Any],
    expected: EntitlementStatus,
) -> None:
    result = _check(artifacts, **changes)
    assert result.status is expected
    assert result.operation_permitted is False
    assert result.as_dict()["operation_permitted"] is False
    assert result.commercially_eligible is (expected is EntitlementStatus.ELIGIBLE)


@pytest.mark.parametrize("field,value", [
    ("edition", "community"),
    ("max_servers", 99),
    ("expires_at", "2030-01-01T00:00:00Z"),
    ("features", ["audit", "hardening", "advanced_reports"]),
    ("license_id", "substituted-license"),
])
def test_tampered_license_never_grants_entitlement(
    artifacts: Any, field: str, value: Any,
) -> None:
    license_doc, activation_doc, revocations, keys = artifacts
    changed = json.loads(license_doc)
    changed["payload"][field] = value
    candidate = _json(changed)
    assert not verify_license(candidate, keys).authenticated
    result = validate_entitlement(
        candidate, keys, operation="hardening", server_id="server-a",
        registered_server_ids=[], installation_id=_INSTALL,
        activation_document=activation_doc,
        revocation_document=revocations,
        now=datetime(2026, 6, 1, tzinfo=timezone.utc),
    )
    assert result.status is EntitlementStatus.INVALID_LICENSE
    assert not result.commercially_eligible
    assert not result.operation_permitted


def test_no_revocation_authority_is_not_eligible(artifacts: Any) -> None:
    result = _check(artifacts, revocation_document=None)
    assert result.status is EntitlementStatus.REVOCATION_UNKNOWN
    assert result.event()["commercially_eligible"] is False


def test_outdated_revocation_snapshot_fails_closed(artifacts: Any) -> None:
    license_doc, activation_doc, revocations, keys = artifacts
    result = validate_entitlement(
        license_doc, keys, operation="hardening", server_id="server-a",
        registered_server_ids=[], installation_id=_INSTALL,
        activation_document=activation_doc, revocation_document=revocations,
        now=datetime(2026, 12, 31, tzinfo=timezone.utc),
    )
    assert result.status is EntitlementStatus.ELIGIBLE
    check = check_revocation(
        revocations, keys, license_id="adapter-test-license",
        activation_id="act-" + "b" * 32,
        license_issuer_key_id="adapter-test-key",
        activation_issuer_key_id="adapter-test-key",
        now=datetime(2027, 1, 1, tzinfo=timezone.utc),
    )
    assert check.status is RevocationStatus.UNKNOWN


def test_advisory_api_does_not_touch_filesystem(
    artifacts: Any, tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(tmp_path)
    before = tuple(tmp_path.iterdir())
    result = _check(artifacts)
    assert result.status is EntitlementStatus.ELIGIBLE
    assert tuple(tmp_path.iterdir()) == before


def test_recovery_not_gated_by_entitlement(artifacts: Any) -> None:
    """Unknown operation is rejected, not intercepted by a recovery handler."""
    for operation in ("rollback", "recovery", "verify_evidence", "export_existing"):
        result = _check(artifacts, operation=operation)
        assert result.status is EntitlementStatus.INVALID_REQUEST
        assert result.operation_permitted is False
    # This proves no recovery handler is implemented here, not that Module 00
    # recovery works; the latter requires independent integration acceptance.
