"""Operator-facing SG07 offline end-to-end checks and M00 readiness.

Never launches Lynis, subprocesses, SSH or privileged commands. Replay is
explicitly synthetic; offline imports cannot establish remote authenticity.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any
from uuid import UUID

from .audit_quality import assess_comparison
from .baseline import archive_originals, build_baseline, save_baseline, verify_files
from .benchmark import compare_audits
from .evidence_verifier import verify_baseline_archive
from .history import export_audit, verify_export
from .installation import Status, run
from .lynis_parser import parse_report


def _read_document(path: Path) -> dict[str, Any]:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 16 * 1024 * 1024:
        raise ValueError("unsafe_or_oversized_json_file")
    document = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(document, dict):
        raise ValueError("invalid_json_document")
    return document


def _server_id(value: str) -> str:
    canonical = str(UUID(value))
    if canonical != value:
        raise ValueError("noncanonical_server_id")
    return canonical


def _emit(document: dict[str, Any]) -> None:
    print(json.dumps(document, sort_keys=True, ensure_ascii=False))


def _import(report: Path, log: Path, destination: Path, server_id: str) -> dict[str, Any]:
    """Import external files without pretending an M00 attestation exists."""
    if not destination.parent.is_dir() or destination.parent.is_symlink():
        raise ValueError("destination_parent_must_exist")
    baseline = build_baseline(report, log, _server_id(server_id))
    save_baseline(baseline, destination)
    archive_originals(baseline, report, log, destination)
    if not verify_files(baseline, report, log):
        raise ValueError("originals_changed_during_import")
    verification = verify_baseline_archive(destination)
    if not verification.valid:
        raise ValueError("archived_evidence_failed_verification")
    return {
        "status": "OFFLINE_UNVERIFIED",
        "hardening_index": baseline["lynis"]["hardening_index"],
        "archive": str(destination),
        "integrity": "PASS",
        "remote_authenticity": "UNVERIFIED",
    }


def _verify(path: Path) -> dict[str, Any]:
    result = verify_baseline_archive(path)
    return {
        "status": "PASS" if result.valid else "FAIL",
        "checked": list(result.checked_files),
        "issues": list(result.issues),
        "remote_authenticity": "NOT_CHECKED",
    }


def _compare(before: Path, after: Path, destination: Path) -> dict[str, Any]:
    first = _read_document(before)
    second = _read_document(after)
    result = {
        "benchmark": compare_audits(first, second),
        "quality": assess_comparison(first, second),
        "remote_authenticity": "NOT_CHECKED",
    }
    if destination.parent.is_symlink() or not destination.parent.is_dir():
        raise ValueError("destination_parent_must_exist")
    from .baseline import _write_new, _json_bytes  # reuse exclusive writes
    _write_new(destination, _json_bytes(result))
    return {
        "status": "DESCRIPTIVE_ONLY",
        "output": str(destination),
        "regression_status": result["benchmark"]["regression_status"],
        "hardening_index_delta": result["benchmark"]["hardening_index_delta"],
    }


def _replay(fixtures: Path, destination: Path, server_id: str) -> dict[str, Any]:
    """End-to-end offline integration with SYNTHETIC test files only."""
    if destination.exists() or destination.is_symlink():
        raise ValueError("replay_directory_already_exists")
    if destination.parent.is_symlink() or not destination.parent.is_dir():
        raise ValueError("destination_parent_must_exist")
    before_report = fixtures / "lynis_before.dat"
    after_report = fixtures / "lynis_after.dat"
    if not before_report.is_file() or not after_report.is_file():
        raise ValueError("fixture_reports_missing")
    # The replay log is a static test fixture, never a real Lynis process log.
    from .baseline import _write_new, _json_bytes
    destination.mkdir(mode=0o700)
    log = destination / "synthetic_lynis.log"
    _write_new(log, b"SG07 SYNTHETIC REPLAY - NO REMOTE EXECUTION\n")
    snapshots: list[dict[str, Any]] = []
    for label, report in (("before", before_report), ("after", after_report)):
        target = destination / label
        baseline = build_baseline(report, log, _server_id(server_id))
        save_baseline(baseline, target)
        archive_originals(baseline, report, log, target)
        validation = verify_baseline_archive(target)
        if not validation.valid:
            raise ValueError("synthetic_archive_verification_failed")
        snapshots.append(baseline)
    benchmark = compare_audits(*snapshots)
    quality = assess_comparison(*snapshots)
    _write_new(destination / "comparison.json", _json_bytes({
        "benchmark": benchmark,
        "quality": quality,
        "source": "SYNTHETIC_FIXTURES",
        "remote_authenticity": "UNVERIFIED",
    }))
    export_audit(destination, "benchmark-export", {
        "server_id": server_id,
        "source": "SYNTHETIC_FIXTURES",
        "benchmark": benchmark,
        "quality": quality,
    })
    if not verify_export(destination / "benchmark-export"):
        raise ValueError("synthetic_history_verification_failed")
    return {
        "status": "REPLAY_PASS_NOT_LIVE",
        "source": "SYNTHETIC_FIXTURES",
        "hardening_index_before": benchmark["hardening_index_before"],
        "hardening_index_after": benchmark["hardening_index_after"],
        "regression_status": benchmark["regression_status"],
        "local_integrity": "PASS",
        "remote_authenticity": "UNVERIFIED",
        "output": str(destination),
    }


def _readiness() -> dict[str, Any]:
    """Signal the actual missing authorization boundary; never probe VM."""
    result = run(None, approved_install=False, output=Path("unused"),
                 server_id="00000000-0000-4000-8000-000000000001")
    return {
        "status": "BLOCKED_M00",
        "installation_status": result.status.value,
        "required_operations": [
            "audit.lynis.inspect", "package.install.lynis", "audit.lynis.run",
        ],
        "live_audit_attempted": False,
        "sg07_p1": "NOT_HOMOLOGATED",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("readiness", help="show M00 authorization dependency")
    imported = commands.add_parser("import-offline", help="unverified external Lynis evidence")
    imported.add_argument("--report", type=Path, required=True)
    imported.add_argument("--log", type=Path, required=True)
    imported.add_argument("--output", type=Path, required=True)
    imported.add_argument("--server-id", required=True)
    verify = commands.add_parser("verify", help="read-only SHA-256 archive check")
    verify.add_argument("--archive", type=Path, required=True)
    compare = commands.add_parser("compare", help="same-host descriptive comparison")
    compare.add_argument("--before", type=Path, required=True)
    compare.add_argument("--after", type=Path, required=True)
    compare.add_argument("--output", type=Path, required=True)
    replay = commands.add_parser("replay", help="synthetic end-to-end smoke test")
    replay.add_argument("--output", type=Path, required=True)
    replay.add_argument("--server-id", required=True)
    replay.add_argument("--fixtures", type=Path, default=Path(__file__).parent /
                        "tests" / "fixtures")
    args = parser.parse_args(argv)
    try:
        if args.command == "readiness":
            _emit(_readiness())
            return 3
        if args.command == "import-offline":
            _emit(_import(args.report, args.log, args.output, args.server_id))
        elif args.command == "verify":
            result = _verify(args.archive)
            _emit(result)
            return 0 if result["status"] == "PASS" else 2
        elif args.command == "compare":
            _emit(_compare(args.before, args.after, args.output))
        elif args.command == "replay":
            _emit(_replay(args.fixtures, args.output, args.server_id))
        return 0
    except (OSError, ValueError, TypeError, KeyError) as exc:
        _emit({"status": "FAIL", "reason": str(exc)})
        return 2


if __name__ == "__main__":
    sys.exit(main())
