"""SG03 fusion regression tests; no privileged requests or writes."""
from __future__ import annotations

from copy import deepcopy
from unittest.mock import patch

import pytest

from modules.module_03.privileged_read.assessment import (
    SignedExchange, assess_authenticated,
)
from modules.module_03.privileged_read.verified import (
    VerificationError, VerifiedReading,
)


KEYS = ("fs.protected_hardlinks", "fs.protected_symlinks")
PINS = {
    "agent_pin": {"id": "agent"},
    "controller_pin": {"id": "controller"},
    "broker_pin": {"id": "broker"},
    "expected_server_id": "vm-01",
}


def baseline() -> dict:
    names = (
        ("KRN-001", "kernel.randomize_va_space", "2"),
        ("KRN-002", "kernel.kptr_restrict", "1"),
        ("KRN-003", "kernel.dmesg_restrict", "1"),
        ("KRN-004", KEYS[0], "1"),
        ("KRN-005", KEYS[1], "1"),
        ("KRN-006", "kernel.yama.ptrace_scope", "1"),
    )
    return {
        "module_id": "03", "assessment": "kernel_runtime_baseline",
        "changes_performed": False, "execution_authorized": False,
        "source": "local_procfs_read_unattested",
        "controls": [{"control_id": cid, "key": key, "expected": expected,
                      "observed": None if key in KEYS else expected,
                      "status": "INCONCLUSIVE" if key in KEYS else "PASS",
                      "persistence": "NOT_VERIFIED"}
                     for cid, key, expected in names],
    }


def exchanges() -> dict[str, SignedExchange]:
    return {key: SignedExchange(f"req-{idx}".encode(),
                                f"res-{idx}".encode())
            for idx, key in enumerate(KEYS)}


def verified(request: bytes, response: bytes, **kwargs: object) -> VerifiedReading:
    index = int(request.decode().split("-")[1])
    return VerifiedReading(KEYS[index], 1, f"req-{index}",
                           f"execution-{index}", "vm-01")


def test_authenticated_two_controls() -> None:
    original = baseline()
    before = deepcopy(original)
    with patch("modules.module_03.privileged_read.assessment.verify_response",
               side_effect=verified):
        result = assess_authenticated(original, exchanges(), **PINS)
    assert result["e2e_status"] == "VERIFIED"
    assert result["authenticated_count"] == 2
    assert result["summary"] == {"PASS": 6, "FAIL": 0,
                                 "INCONCLUSIVE": 0, "ERROR": 0}
    assert original == before
    assert result["execution_authorized"] is False
    assert all(result["evidence"][key]["verification"] == "VERIFIED"
               for key in KEYS)
    assert (result["controls"][0]["evidence_source"]
            == "local_procfs_read_unattested")


def test_missing_proof_stays_inconclusive() -> None:
    with patch("modules.module_03.privileged_read.assessment.verify_response",
               side_effect=verified):
        result = assess_authenticated(baseline(), {KEYS[0]: exchanges()[KEYS[0]]},
                                      **PINS)
    assert result["e2e_status"] == "INCOMPLETE"
    assert result["summary"]["INCONCLUSIVE"] == 1
    assert result["evidence"][KEYS[1]]["verification"] == "UNAVAILABLE"


def test_failed_signature_never_passes() -> None:
    with patch("modules.module_03.privileged_read.assessment.verify_response",
               side_effect=VerificationError("bad signature")):
        result = assess_authenticated(baseline(), exchanges(), **PINS)
    assert result["summary"]["INCONCLUSIVE"] == 2
    assert result["e2e_status"] == "INCOMPLETE"


def test_wrong_target_rejected() -> None:
    def wrong(request: bytes, response: bytes, **kwargs: object) -> VerifiedReading:
        reading = verified(request, response)
        return VerifiedReading(reading.parameter, 1, reading.request_id,
                               reading.execution_id, "other-vm")
    with patch("modules.module_03.privileged_read.assessment.verify_response",
               side_effect=wrong):
        result = assess_authenticated(baseline(), exchanges(), **PINS)
    assert result["summary"]["INCONCLUSIVE"] == 2


def test_authenticated_deviation_is_fail() -> None:
    def noncompliant(
        request: bytes, response: bytes, **kwargs: object
    ) -> VerifiedReading:
        reading = verified(request, response)
        return VerifiedReading(reading.parameter, 0, reading.request_id,
                               reading.execution_id, reading.server_id)
    with patch("modules.module_03.privileged_read.assessment.verify_response",
               side_effect=noncompliant):
        result = assess_authenticated(baseline(), exchanges(), **PINS)
    assert result["summary"]["FAIL"] == 2
    assert result["e2e_status"] == "VERIFIED"


def test_duplicate_execution_inconclusive() -> None:
    def duplicate(request: bytes, response: bytes, **kwargs: object) -> VerifiedReading:
        reading = verified(request, response)
        return VerifiedReading(reading.parameter, 1, "same", "same", "vm-01")
    with patch("modules.module_03.privileged_read.assessment.verify_response",
               side_effect=duplicate):
        result = assess_authenticated(baseline(), exchanges(), **PINS)
    assert result["summary"]["INCONCLUSIVE"] == 1


def test_foreign_key_rejected() -> None:
    with pytest.raises(ValueError):
        bad = {"kernel.hostname": SignedExchange(b"x", b"y")}
        assess_authenticated(baseline(), bad, **PINS)


def test_mismatched_baseline_rejected() -> None:
    report = baseline()
    report["controls"][3]["expected"] = "0"
    with pytest.raises(ValueError):
        assess_authenticated(report, {}, **PINS)


def test_never_upgrade_existing_local_proof() -> None:
    report = baseline()
    report["controls"][3]["status"] = "PASS"
    report["controls"][3]["observed"] = "1"
    result = assess_authenticated(report, {}, **PINS)
    assert result["controls"][3]["status"] == "INCONCLUSIVE"
