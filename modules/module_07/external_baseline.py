"""Import genuine external Lynis artifacts without M00 authenticity claims.

This module never executes commands or touches privileged services.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import Any
from uuid import UUID

from .baseline import archive_originals, build_baseline, save_baseline
from .evidence_verifier import verify_baseline_archive
from .semantic_audit import inspect_archive

_SHA_LINE = re.compile(r"^([a-fA-F0-9]{64})  ([A-Za-z0-9_.-]+)$")
_EXPECTED = frozenset({"lynis.log", "lynis-report.dat"})


class ExternalBaselineError(ValueError):
    """Invalid or inconsistent external evidence."""


def _sha256(path: Path) -> str:
    if not path.is_file() or path.is_symlink():
        raise ExternalBaselineError("unsafe_evidence_path")
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(65536), b""):
            digest.update(block)
    return digest.hexdigest()


def _manifest(path: Path) -> dict[str, str]:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 4096:
        raise ExternalBaselineError("unsafe_sha256_manifest")
    entries: dict[str, str] = {}
    for line in path.read_text(encoding="ascii").splitlines():
        match = _SHA_LINE.fullmatch(line)
        if match is None or match[2] not in _EXPECTED or match[2] in entries:
            raise ExternalBaselineError("invalid_sha256_manifest")
        entries[match[2]] = match[1].lower()
    if set(entries) != _EXPECTED:
        raise ExternalBaselineError("incomplete_sha256_manifest")
    return entries


def import_external(
    report: Path, log: Path, manifest: Path, destination: Path,
    server_id: str, expected_index: int, execution_id: str | None = None,
) -> dict[str, Any]:
    """Ingest external originals, fail closed on mismatched indexes/hashes."""
    if expected_index < 0 or expected_index > 100:
        raise ExternalBaselineError("invalid_expected_index")
    if destination.exists() or destination.is_symlink():
        raise ExternalBaselineError("destination_already_exists")
    if not destination.parent.is_dir() or destination.parent.is_symlink():
        raise ExternalBaselineError("unsafe_destination_parent")
    try:
        canonical_id = str(UUID(server_id))
    except ValueError as exc:
        raise ExternalBaselineError("invalid_server_id") from exc
    if canonical_id != server_id:
        raise ExternalBaselineError("noncanonical_server_id")
    if execution_id is not None:
        try:
            if str(UUID(execution_id)) != execution_id:
                raise ValueError("noncanonical")
        except ValueError as exc:
            raise ExternalBaselineError("invalid_execution_id") from exc
    expected_hashes = _manifest(manifest)
    if _sha256(log) != expected_hashes["lynis.log"]:
        raise ExternalBaselineError("lynis_log_sha256_mismatch")
    if _sha256(report) != expected_hashes["lynis-report.dat"]:
        raise ExternalBaselineError("lynis_report_sha256_mismatch")
    baseline = build_baseline(report, log, server_id)
    index = baseline["lynis"]["hardening_index"]
    if index != expected_index:
        raise ExternalBaselineError("reported_hardening_index_mismatch")
    baseline["source"] = "external_lab_audit"
    baseline["execution"]["status"] = "external_unverified"
    baseline["execution"]["authorized"] = False
    baseline["execution"]["signed"] = False
    baseline["execution"]["broker_executed"] = False
    baseline["execution"]["signature_verified"] = False
    baseline["execution"]["authorization_verified"] = False
    if execution_id is not None:
        baseline["execution"]["external_execution_id_claim"] = execution_id
    save_baseline(baseline, destination)
    archive_originals(baseline, report, log, destination)
    integrity = verify_baseline_archive(destination)
    if not integrity.valid:
        raise ExternalBaselineError("archived_evidence_integrity_failed")
    inspected = inspect_archive(destination)
    if inspected["semantic_consistency"] != "PASS":
        raise ExternalBaselineError("archived_evidence_semantic_mismatch")
    if _sha256(destination / "lynis_log.original") != expected_hashes["lynis.log"]:
        raise ExternalBaselineError("archived_log_hash_mismatch")
    if _sha256(destination / "report_dat.original") != expected_hashes["lynis-report.dat"]:
        raise ExternalBaselineError("archived_report_hash_mismatch")
    return {
        "status": "SG07_BASELINE_PASS_EXTERNAL_UNVERIFIED",
        "sg07_baseline": "PASS",
        "index": index,
        "source": "external_lab_audit",
        "signed": False,
        "authorization_verified": False,
        "integrity": "PASS",
        "semantic_consistency": "PASS",
        "archive": str(destination),
        "sha256": {"lynis.log": expected_hashes["lynis.log"],
                   "lynis-report.dat": expected_hashes["lynis-report.dat"]},
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", required=True, type=Path)
    parser.add_argument("--log", required=True, type=Path)
    parser.add_argument("--sha256sums", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--server-id", required=True)
    parser.add_argument("--expected-index", type=int, required=True)
    parser.add_argument("--execution-id")
    args = parser.parse_args(argv)
    try:
        result = import_external(
            args.report, args.log, args.sha256sums, args.output,
            args.server_id, args.expected_index, args.execution_id,
        )
    except (OSError, ValueError, UnicodeError) as exc:
        print(json.dumps({"status": "FAIL", "reason": str(exc)}, sort_keys=True))
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
