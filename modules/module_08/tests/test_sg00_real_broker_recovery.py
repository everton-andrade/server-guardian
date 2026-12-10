"""SG08/C02-P2: exercise the actual SG00 fixture broker, never host settings.

Runs only in the full v0.3 checkout, where tools.p2_privileged_broker exists.
The caller explicitly chooses an isolated temporary root and disables root-only
checks reserved for the production broker's immutable state path.
"""

from __future__ import annotations

from pathlib import Path
import sys

import pytest

from modules.module_08.adapters.controller import EntitlementResult, EntitlementStatus
from modules.module_08.adapters.sg00_preflight_bridge import (
    GateStatus,
    RequestKind,
    evaluate_sg00_sg08_gate,
)

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))

broker = pytest.importorskip(
    "tools.p2_privileged_broker",
    reason="Requires original v0.3 tools/p2_privileged_broker.py and transaction_lab.py",
)


class _Decision:
    value = "allow_planning"


class _Preflight:
    decision = _Decision()


def _gate(kind: RequestKind, *, existing: bool = False) -> GateStatus:
    denied = EntitlementResult(status=EntitlementStatus.EXPIRED)
    return evaluate_sg00_sg08_gate(
        kind,
        _Preflight(),
        entitlement=denied,
        existing_transaction_verified=existing,
    ).status


@pytest.mark.parametrize("status", [
    EntitlementStatus.EXPIRED,
    EntitlementStatus.INVALID_LICENSE,
    EntitlementStatus.ACTIVATION_REQUIRED,
    EntitlementStatus.REVOKED,
])
def test_invalid_entitlements_deny_new_work(status: EntitlementStatus) -> None:
    license_result = EntitlementResult(status=status)
    decision = evaluate_sg00_sg08_gate(
        RequestKind.NEW_HARDENING, _Preflight(), entitlement=license_result,
    )
    assert decision.status is GateStatus.DENIED_COMMERCIAL
    assert decision.execution_permitted is False


def test_rollback_prepared_with_expired_license(tmp_path: Path) -> None:
    assert _gate(RequestKind.NEW_HARDENING) is GateStatus.DENIED_COMMERCIAL
    assert _gate(RequestKind.RECOVER_TRANSACTION) is GateStatus.RECOVERY_NOT_LICENSE_GATED
    state = tmp_path / "broker"
    broker.execute("initialize", root=state, require_root=False)
    before = (state / "fixtures" / "control.txt").read_bytes()
    prepared = broker.execute(
        "prepare", payload="lab_alpha", root=state, require_root=False,
    )
    txid = prepared["txid"]
    assert prepared["status"] == "prepared"
    assert broker.execute("status", txid=txid, root=state,
                          require_root=False)["status"] == "prepared"
    recovered = broker.execute("recover", root=state, require_root=False)
    assert {"id": txid, "status": "rolled_back"} in recovered["recovery"]
    assert (state / "fixtures" / "control.txt").read_bytes() == before
    assert recovered["unresolved"] == []


def test_interrupted_apply_recovery_with_expired_license(tmp_path: Path) -> None:
    state = tmp_path / "broker"
    broker.execute("initialize", root=state, require_root=False)
    original = (state / "fixtures" / "control.txt").read_bytes()
    prepared = broker.execute(
        "prepare", payload="lab_beta", root=state, require_root=False,
    )
    txid = prepared["txid"]
    assert _gate(RequestKind.CONTINUE_TRANSACTION, existing=True) is (
        GateStatus.CONTINUATION_NOT_LICENSE_GATED
    )
    broker.execute("apply", txid=txid, payload="lab_beta", interrupt=True,
                   root=state, require_root=False)
    assert broker.execute("status", txid=txid, root=state,
                          require_root=False)["status"] == "applying"
    assert _gate(RequestKind.RECOVER_TRANSACTION) is GateStatus.RECOVERY_NOT_LICENSE_GATED
    result = broker.execute("recover", root=state, require_root=False)
    assert {"id": txid, "status": "rolled_back"} in result["recovery"]
    assert result["unresolved"] == []
    assert (state / "fixtures" / "control.txt").read_bytes() == original


def test_recovery_is_idempotent_with_invalid_license(tmp_path: Path) -> None:
    state = tmp_path / "broker"
    broker.execute("initialize", root=state, require_root=False)
    prepared = broker.execute("prepare", payload="lab_alpha", root=state,
                              require_root=False)
    assert _gate(RequestKind.RECOVERY_DIAGNOSTIC) is GateStatus.RECOVERY_NOT_LICENSE_GATED
    broker.execute("recover", root=state, require_root=False)
    second = broker.execute("recover", root=state, require_root=False)
    assert second["recovery"] == []
    assert second["unresolved"] == []
    assert broker.execute("status", txid=prepared["txid"], root=state,
                          require_root=False)["status"] == "rolled_back"


def test_broker_paths_not_mutated_outside_fixture(tmp_path: Path) -> None:
    state = tmp_path / "broker"
    unrelated = tmp_path / "customer.conf"
    unrelated.write_bytes(b"preserve=true\n")
    broker.execute("initialize", root=state, require_root=False)
    broker.execute("prepare", payload="lab_alpha", root=state, require_root=False)
    broker.execute("recover", root=state, require_root=False)
    assert unrelated.read_bytes() == b"preserve=true\n"
