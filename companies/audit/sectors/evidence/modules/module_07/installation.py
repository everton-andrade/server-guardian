"""Fail-closed orchestration for M00-authorized Lynis installation and audit.

This module contains no SSH, subprocess or privileged execution mechanism.
A future M00 adapter must validate remote receipts before returning observations.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Protocol

from .baseline import (
    archive_originals,
    build_baseline,
    save_baseline,
    verify_files,
)

PACKAGE = "lynis"
ALLOWED_SOURCES = frozenset({"debian_official", "ubuntu_official"})


class Status(str, Enum):
    """Machine-readable lifecycle status."""

    AUTHORIZATION_UNAVAILABLE = "installation_authorization_unavailable"
    APPROVAL_REQUIRED = "installation_approval_required"
    INSPECTION_FAILED = "installation_inspection_failed"
    VERIFICATION_FAILED = "installation_verification_failed"
    AUDIT_FAILED = "audit_failed"
    BASELINE_FAILED = "baseline_failed"
    PASS = "pass"


@dataclass(frozen=True)
class Inspection:
    """Authenticated remote observations, validated by the M00 adapter."""

    os_id: str
    os_version: str
    installed: bool
    package_name: str | None
    package_version: str | None
    package_source: str | None
    executable_version: str | None
    executable_works: bool
    receipt_id: str


@dataclass(frozen=True)
class InstallReceipt:
    """M00-verifiable outcome of the restricted package operation."""

    authorized: bool
    successful: bool
    receipt_id: str


@dataclass(frozen=True)
class AuditArtifacts:
    """Paths to bytes transferred and authenticated by the M00 adapter."""

    report: Path
    log: Path
    receipt_id: str
    receipt_verified: bool
    complete: bool


@dataclass(frozen=True)
class Result:
    """Operation result; never claims success without evidence."""

    status: Status
    reason: str
    installed: bool = False
    baseline_path: Path | None = None


class M00LynisPort(Protocol):
    """Required narrow M00 contract; M07 does not implement this port."""

    def inspect_lynis(self) -> Inspection:
        """Return verified installed-package and executable observations."""

    def install_lynis(self, package: str, source: str) -> InstallReceipt:
        """Request allowlisted apt install through M00 broker."""

    def audit_lynis(self) -> AuditArtifacts:
        """Execute allowlisted audit and transfer authenticated originals."""


def _functional(observation: Inspection) -> bool:
    """Require both official-package provenance and real binary execution."""
    return (
        observation.os_id in {"ubuntu", "debian"}
        and bool(observation.os_version)
        and observation.installed
        and observation.package_name == PACKAGE
        and bool(observation.package_version)
        and observation.package_source in ALLOWED_SOURCES
        and bool(observation.executable_version)
        and observation.executable_works
        and bool(observation.receipt_id)
    )


def _inspect(port: M00LynisPort) -> Inspection | None:
    try:
        observation = port.inspect_lynis()
    except (OSError, RuntimeError, ValueError, TimeoutError, AttributeError):
        return None
    if not isinstance(observation, Inspection) or not observation.receipt_id:
        return None
    return observation


def _install(port: M00LynisPort, source: str) -> bool:
    try:
        receipt = port.install_lynis(PACKAGE, source)
    except (OSError, RuntimeError, ValueError, TimeoutError, AttributeError):
        return False
    return (
        isinstance(receipt, InstallReceipt)
        and receipt.authorized
        and receipt.successful
        and bool(receipt.receipt_id)
    )


def _capture(
    port: M00LynisPort,
    output: Path,
    server_id: str,
    inventory: dict[str, object] | None,
) -> Result:
    try:
        artifacts = port.audit_lynis()
    except (OSError, RuntimeError, ValueError, TimeoutError, AttributeError):
        return Result(Status.AUDIT_FAILED, "authorized_audit_failed", True)
    if (
        not isinstance(artifacts, AuditArtifacts)
        or not artifacts.receipt_verified
        or not artifacts.receipt_id
    ):
        return Result(Status.AUDIT_FAILED, "unverified_audit_receipt", True)
    if not artifacts.complete:
        return Result(Status.AUDIT_FAILED, "audit_incomplete", True)
    try:
        baseline = build_baseline(
            artifacts.report, artifacts.log, server_id, inventory
        )
        if baseline["coverage"]["status"] == "INCOMPLETE":
            return Result(Status.BASELINE_FAILED, "invalid_lynis_report", True)
        # M00 is responsible for verifying the receipt and authenticating bytes.
        # Do not claim signed/authorized in existing offline baseline schema.
        baseline["m00_audit_receipt_id"] = artifacts.receipt_id
        baseline["m00_receipt_verified_by_adapter"] = True
        save_baseline(baseline, output)
        archive_originals(baseline, artifacts.report, artifacts.log, output)
        if not verify_files(baseline, artifacts.report, artifacts.log):
            return Result(Status.BASELINE_FAILED, "source_evidence_changed", True)
    except (OSError, ValueError, TypeError, KeyError):
        return Result(Status.BASELINE_FAILED, "baseline_persistence_failed", True)
    return Result(Status.PASS, "baseline_created_with_verified_receipt", True, output)


def run(
    port: M00LynisPort | None,
    *,
    approved_install: bool,
    output: Path,
    server_id: str,
    inventory: dict[str, object] | None = None,
) -> Result:
    """Perform authorized inspect/install/verify/audit; never use local apt.

    Missing integration fails closed, including when installation was approved.
    """
    if port is None:
        return Result(Status.AUTHORIZATION_UNAVAILABLE, "m00_port_missing")
    observation = _inspect(port)
    if observation is None:
        return Result(Status.INSPECTION_FAILED, "verified_inventory_unavailable")
    if observation.os_id not in {"ubuntu", "debian"}:
        return Result(Status.INSPECTION_FAILED, "unsupported_distribution")
    if not observation.installed:
        if not approved_install:
            return Result(Status.APPROVAL_REQUIRED, "explicit_approval_required")
        source = f"{observation.os_id}_official"
        if not _install(port, source):
            return Result(Status.AUTHORIZATION_UNAVAILABLE, "install_not_authorized")
        observation = _inspect(port)
        if observation is None:
            return Result(Status.VERIFICATION_FAILED, "post_install_inspection_failed")
    if not _functional(observation):
        return Result(Status.VERIFICATION_FAILED, "lynis_not_functional")
    return _capture(port, output, server_id, inventory)
