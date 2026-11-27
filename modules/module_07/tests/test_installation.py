"""Contract tests: no privileged path exists in M07."""
from __future__ import annotations

import json
from pathlib import Path
from uuid import uuid4

from modules.module_07.installation import (
    AuditArtifacts,
    Inspection,
    InstallReceipt,
    Status,
    run,
)


class FakePort:
    """Simulated M00 adapter; does not execute commands."""

    def __init__(self, tmp_path: Path, installed: bool = False) -> None:
        self.installed = installed
        self.calls: list[str] = []
        self.report = tmp_path / "report.dat"
        self.log = tmp_path / "lynis.log"
        self.report.write_text(
            "lynis_version=3.0.0\nhardening_index=66\n", encoding="utf-8"
        )
        self.log.write_text("original log\n", encoding="utf-8")
        self.audit_verified = True
        self.functional = True

    def inspect_lynis(self) -> Inspection:
        self.calls.append("inspect")
        return Inspection(
            os_id="ubuntu",
            os_version="22.04",
            installed=self.installed,
            package_name="lynis" if self.installed else None,
            package_version="3.0.0" if self.installed else None,
            package_source="ubuntu_official" if self.installed else None,
            executable_version="3.0.0" if self.installed else None,
            executable_works=self.functional and self.installed,
            receipt_id="verified-inspection",
        )

    def install_lynis(self, package: str, source: str) -> InstallReceipt:
        assert (package, source) == ("lynis", "ubuntu_official")
        self.calls.append("install")
        self.installed = True
        return InstallReceipt(True, True, "verified-install")

    def audit_lynis(self) -> AuditArtifacts:
        self.calls.append("audit")
        return AuditArtifacts(
            self.report, self.log, "verified-audit", self.audit_verified, True
        )


def test_no_port_fails_closed(tmp_path: Path) -> None:
    result = run(None, approved_install=True, output=tmp_path / "out",
                 server_id=str(uuid4()))
    assert result.status == Status.AUTHORIZATION_UNAVAILABLE
    assert not (tmp_path / "out").exists()


def test_requires_explicit_approval(tmp_path: Path) -> None:
    port = FakePort(tmp_path)
    result = run(port, approved_install=False, output=tmp_path / "out",
                 server_id=str(uuid4()))
    assert result.status == Status.APPROVAL_REQUIRED
    assert port.calls == ["inspect"]


def test_install_then_verify_and_capture(tmp_path: Path) -> None:
    port = FakePort(tmp_path)
    output = tmp_path / "out"
    result = run(port, approved_install=True, output=output,
                 server_id=str(uuid4()))
    assert result.status == Status.PASS
    assert port.calls == ["inspect", "install", "inspect", "audit"]
    saved = json.loads((output / "baseline.json").read_text())
    assert saved["lynis"]["hardening_index"] == 66
    assert len(saved["original_files"]["lynis_log"]["sha256"]) == 64
    assert len(saved["original_files"]["report_dat"]["sha256"]) == 64
    assert (output / "baseline.html").exists()
    assert (output / "report_dat.original").read_bytes() == port.report.read_bytes()


def test_installed_skips_install(tmp_path: Path) -> None:
    port = FakePort(tmp_path, installed=True)
    result = run(port, approved_install=False, output=tmp_path / "out",
                 server_id=str(uuid4()))
    assert result.status == Status.PASS
    assert port.calls == ["inspect", "audit"]


def test_nonfunctional_install_is_rejected(tmp_path: Path) -> None:
    port = FakePort(tmp_path)
    port.functional = False
    result = run(port, approved_install=True, output=tmp_path / "out",
                 server_id=str(uuid4()))
    assert result.status == Status.VERIFICATION_FAILED
    assert "audit" not in port.calls


def test_unsigned_audit_is_rejected(tmp_path: Path) -> None:
    port = FakePort(tmp_path, installed=True)
    port.audit_verified = False
    result = run(port, approved_install=False, output=tmp_path / "out",
                 server_id=str(uuid4()))
    assert result.status == Status.AUDIT_FAILED
    assert not (tmp_path / "out").exists()
