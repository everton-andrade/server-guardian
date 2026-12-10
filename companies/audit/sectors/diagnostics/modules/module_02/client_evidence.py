"""Unsigned, verifiable before/after client evidence; never changes target files."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

from .assurance import build_assurance
from .comparison import compare_manifests
from .evidence import canonical_bytes, evidence_descriptor

MAX_INPUT_BYTES = 32 * 1024 * 1024


def _load(path: Path) -> dict[str, Any]:
    """Load bounded JSON, refusing symlinks and non-regular files."""
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    fd = os.open(path, flags)
    try:
        import stat
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_INPUT_BYTES:
            raise ValueError("Input is not a bounded regular file")
        with os.fdopen(os.dup(fd), "rb") as stream:
            raw = stream.read(MAX_INPUT_BYTES + 1)
        if len(raw) > MAX_INPUT_BYTES:
            raise ValueError("Input too large")
    finally:
        os.close(fd)
    value = json.loads(raw)
    if not isinstance(value, dict):
        raise ValueError("JSON root must be an object")
    return value


def build_report(before: dict[str, Any], after: dict[str, Any]) -> dict[str, Any]:
    """Bind exact source snapshots to their conservative comparison."""
    comparison = compare_manifests(before, after)
    assurance = build_assurance(before, after)
    for snapshot in (before, after):
        if not isinstance(snapshot.get("complete"), bool):
            raise ValueError("Missing snapshot completeness flag")
        if not isinstance(snapshot.get("problems"), list):
            raise ValueError("Missing snapshot traversal errors")
    return {
        "schema_version": "sg02-client-evidence-1",
        "signature_status": "unsigned",
        "before": evidence_descriptor(before),
        "after": evidence_descriptor(after),
        "comparison": comparison,
        "assurance": assurance,
        "statement": (
            "Observed states only; incomplete coverage prevents whole-tree claims. "
            "SHA-256 detects later modifications to these exact bytes, but does not "
            "attribute changes or provide a digital signature."
        ),
    }


def _write_new(path: Path, data: dict[str, Any]) -> None:
    """Write mode-0600 evidence without overwriting an existing file."""
    encoded = canonical_bytes(data) + b"\n"
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(encoded)
    except BaseException:
        path.unlink(missing_ok=True)
        raise


def verify_report(report: dict[str, Any], before: dict[str, Any], after: dict[str, Any]) -> bool:
    """Check all report fields against original snapshots, without trusting counts."""
    return canonical_bytes(report) == canonical_bytes(build_report(before, after))


def _summary(status: str, report: dict[str, Any] | None = None) -> str:
    if report is None:
        return f"SG02_EVIDENCE={status}"
    assurance = report["assurance"]
    return (f"SG02_EVIDENCE={status} coverage={assurance['status']} "
            f"unchanged={assurance['unchanged_observed']} "
            f"modified={assurance['modified_observed']} "
            f"created={assurance['created_observed']} "
            f"removed={assurance['removed_observed']} "
            f"indeterminate={assurance['indeterminate_entries']} "
            "signed=no")


def main() -> int:
    parser = argparse.ArgumentParser(description="Build/verify unsigned client evidence on Controller")
    sub = parser.add_subparsers(dest="command", required=True)
    for command in ("create", "verify"):
        cmd = sub.add_parser(command)
        cmd.add_argument("--before", type=Path, required=True)
        cmd.add_argument("--after", type=Path, required=True)
        cmd.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    try:
        before = _load(args.before)
        after = _load(args.after)
        if args.command == "create":
            report = build_report(before, after)
            _write_new(args.report, report)
        else:
            report = _load(args.report)
            if not verify_report(report, before, after):
                print("SG02_EVIDENCE=FAIL reason=mismatch")
                return 1
        print(_summary("PASS", report))
        return 0
    except (OSError, ValueError, TypeError, KeyError, OverflowError) as error:
        print(f"SG02_EVIDENCE=FAIL reason={type(error).__name__}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
