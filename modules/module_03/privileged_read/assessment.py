"""Merge authenticated SG00 sysctl reads into a six-control SG03 audit.

Pure data processing: no SSH, sudo, procfs access, or writes.
"""
from __future__ import annotations

from dataclasses import dataclass
import base64
import hashlib
from typing import Any, Mapping

from .verified import VerifiedReading, VerificationError, verify_response

_PROTECTED = {
    "fs.protected_hardlinks": "KRN-004",
    "fs.protected_symlinks": "KRN-005",
}
_REQUIRED = frozenset(_PROTECTED)


@dataclass(frozen=True)
class SignedExchange:
    """Original signed SG00 documents, never reconstructed from JSON."""

    request: bytes
    response: bytes


def _digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _check_baseline(report: Mapping[str, Any]) -> list[dict[str, Any]]:
    if (report.get("module_id") != "03"
            or report.get("assessment") != "kernel_runtime_baseline"
            or report.get("changes_performed") is not False
            or report.get("execution_authorized") is not False
            or report.get("source") != "local_procfs_read_unattested"):
        raise ValueError("Unexpected SG03 baseline schema or origin")
    controls = report.get("controls")
    if type(controls) is not list or len(controls) != 6:
        raise ValueError("Six baseline controls required")
    items: list[dict[str, Any]] = []
    keys: set[str] = set()
    for control in controls:
        if type(control) is not dict or type(control.get("key")) is not str:
            raise ValueError("Invalid baseline control")
        key = control["key"]
        if key in keys:
            raise ValueError("Duplicate baseline control")
        keys.add(key)
        items.append(dict(control))
    if not _REQUIRED.issubset(keys):
        raise ValueError("Protected controls absent")
    for control in items:
        key = control["key"]
        if key in _PROTECTED and (control.get("control_id") != _PROTECTED[key]
                                   or control.get("expected") != "1"):
            raise ValueError("Unexpected protected baseline policy")
    return items


def assess_authenticated(
    baseline: Mapping[str, Any],
    exchanges: Mapping[str, SignedExchange],
    *,
    agent_pin: Mapping[str, str],
    broker_pin: Mapping[str, str],
    controller_pin: Mapping[str, str],
    expected_server_id: str,
) -> dict[str, Any]:
    """Verify each signed exchange and merge only correctly bound results.

    A failed or missing proof remains INCONCLUSIVE, never PASS.
    Production always uses SG00's real Ed25519 verification functions.
    """
    controls = _check_baseline(baseline)
    if type(expected_server_id) is not str or not expected_server_id:
        raise ValueError("Expected target identity is required")
    if not isinstance(exchanges, Mapping) or not set(exchanges).issubset(_REQUIRED):
        raise ValueError("Unsupported exchange parameter")
    authenticated: dict[str, VerifiedReading] = {}
    evidence: dict[str, dict[str, Any]] = {}
    identities: set[tuple[str, str, str]] = set()
    for key in sorted(_REQUIRED):
        exchange = exchanges.get(key)
        if not isinstance(exchange, SignedExchange):
            evidence[key] = {"verification": "UNAVAILABLE"}
            continue
        item: dict[str, Any] = {
            "request_sha256": _digest(exchange.request),
            "response_sha256": _digest(exchange.response),
            "request_b64": base64.b64encode(exchange.request).decode("ascii"),
            "response_b64": base64.b64encode(exchange.response).decode("ascii"),
            "verification": "UNVERIFIED",
        }
        try:
            reading = verify_response(
                exchange.request, exchange.response,
                agent_pin=agent_pin, broker_pin=broker_pin,
                controller_pin=controller_pin,
            )
            if reading.parameter != key or reading.server_id != expected_server_id:
                raise VerificationError("Wrong parameter or target identity")
            identity = (reading.request_id, reading.execution_id, reading.server_id)
            if identity in identities:
                raise VerificationError("Duplicate signed execution")
            identities.add(identity)
            authenticated[key] = reading
            item["verification"] = "VERIFIED"
            item["request_id"] = reading.request_id
            item["execution_id"] = reading.execution_id
            item["server_id"] = reading.server_id
        except (VerificationError, ValueError, TypeError, KeyError):
            pass  # Never upgrade an invalid proof to a collected observation.
        evidence[key] = item
    for control in controls:
        key = control["key"]
        if key not in _REQUIRED:
            control["evidence_source"] = "local_procfs_read_unattested"
            continue
        reading = authenticated.get(key)
        control["evidence_source"] = (
            "sg00_authenticated_read" if reading else "sg00_unverified"
        )
        control["persistence"] = "NOT_VERIFIED"
        if reading is None:
            control["observed"] = None
            control["status"] = "INCONCLUSIVE"
        else:
            control["observed"] = str(reading.value)
            control["status"] = (
                "PASS" if str(reading.value) == control["expected"] else "FAIL"
            )
    states = ("PASS", "FAIL", "INCONCLUSIVE", "ERROR")
    summary = {state: sum(c["status"] == state for c in controls)
               for state in states}
    return {
        "schema_version": 1,
        "module_id": "03",
        "assessment": "kernel_authenticated_read_merge",
        "source": "mixed_sg00_authenticated_and_local_unattested",
        "policy_profile": "krn_initial_six_v1",
        "existing_sg03_kptr_policy_conflict": True,
        "execution_authorized": False,
        "changes_performed": False,
        "post_reboot_verified": False,
        "server_id": expected_server_id,
        "controls": controls,
        "summary": summary,
        "evidence": evidence,
        "authenticated_count": len(authenticated),
        "e2e_status": "VERIFIED" if len(authenticated) == 2 else "INCOMPLETE",
    }
