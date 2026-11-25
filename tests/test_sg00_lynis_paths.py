"""Regression tests for the Debian/Ubuntu Lynis executable location."""
from __future__ import annotations

from pathlib import Path
from uuid import uuid4

from sg00_lynis_backend import ExitState, audit
from sg00_lynis_inspection import CommandObservation, inspect_lynis


def test_inspect_uses_distro_executable(tmp_path: Path) -> None:
    release = tmp_path / "os-release"
    release.write_text('ID=ubuntu\nVERSION_ID="22.04"\n', encoding="utf-8")
    seen: list[list[str]] = []

    def runner(argv: list[str], timeout: int) -> CommandObservation:
        seen.append(argv)
        if argv[0].endswith("dpkg-query"):
            return CommandObservation(0, "install ok installed\n3.0.7-1\n", "", False, None)
        if argv == ["/usr/sbin/lynis", "show", "version"]:
            return CommandObservation(0, "3.0.7\n", "", False, None)
        raise AssertionError(f"Unexpected command: {argv}")

    result = inspect_lynis(runner, release)
    assert result["installed"] is True
    assert result["functional"] is True
    assert result["lynis_version"] == "3.0.7"
    assert ["/usr/sbin/lynis", "show", "version"] in seen


def test_audit_uses_distro_executable(tmp_path: Path) -> None:
    execution_id = str(uuid4())
    seen: list[list[str]] = []

    def runner(argv: list[str], timeout: int) -> ExitState:
        seen.append(argv)
        logfile = Path(argv[argv.index("--logfile") + 1])
        report = Path(argv[argv.index("--report-file") + 1])
        logfile.write_bytes(b"Lynis test log\n")
        report.write_bytes(b"hardening_index=62\n")
        return ExitState(0, False, None)

    result = audit(execution_id, root=tmp_path, runner=runner, check_root=False)
    assert seen[0][0] == "/usr/sbin/lynis"
    assert result["status"] == "collected"
    assert result["hardening_index"] == 62
    assert set(result["artifacts"]) == {"lynis.log", "lynis-report.dat"}
