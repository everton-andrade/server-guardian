"""Capture read-only manifests and create/verify unsigned client evidence."""

from __future__ import annotations

import argparse
import os
from pathlib import Path

from .access_validation import validate_access
from .client_evidence import _load, _write_new, build_report, verify_report
from .snapshot import collect_manifest


def validate_output(root: Path, output: Path) -> None:
    """Require evidence destination outside the audited tree."""
    audited = root.resolve(strict=True)
    parent = output.parent.resolve(strict=True)
    if parent == audited or audited in parent.parents:
        raise ValueError("Evidence destination must be outside audited tree")
    if not parent.is_dir():
        raise ValueError("Output parent is not a directory")


def capture(mode: str, root: Path, output: Path) -> str:
    """Write one immutable, unsigned manifest with restrictive permissions."""
    validate_access(mode, os.geteuid())
    validate_output(root, output)
    manifest = collect_manifest(root)
    _write_new(output, manifest)
    coverage = "COMPLETE" if manifest["complete"] else "PARTIAL"
    return f"SG02_CAPTURE={coverage} mode={mode} saved=yes signed=no"


def report(mode: str, before: Path, after: Path, output: Path) -> str:
    """Bind both exact manifests, without attributing changes to the tool."""
    validate_access(mode, os.geteuid())
    first, second = _load(before), _load(after)
    if first.get("root") != second.get("root"):
        raise ValueError("Different roots")
    validate_output(Path(str(first["root"])), output)
    result = build_report(first, second)
    _write_new(output, result)
    status = result["assurance"]["status"]
    return f"SG02_REPORT={status} mode={mode} saved=yes signed=no"


def main() -> int:
    parser = argparse.ArgumentParser(description="Read-only before/after evidence workflow")
    parser.add_argument("--mode", required=True, choices=("standard", "privileged"))
    sub = parser.add_subparsers(dest="action", required=True)
    capture_cmd = sub.add_parser("capture")
    capture_cmd.add_argument("--root", type=Path, default=Path("/etc"))
    capture_cmd.add_argument("--output", type=Path, required=True)
    report_cmd = sub.add_parser("report")
    report_cmd.add_argument("--before", type=Path, required=True)
    report_cmd.add_argument("--after", type=Path, required=True)
    report_cmd.add_argument("--output", type=Path, required=True)
    verify_cmd = sub.add_parser("verify")
    verify_cmd.add_argument("--before", type=Path, required=True)
    verify_cmd.add_argument("--after", type=Path, required=True)
    verify_cmd.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.action == "capture":
            line = capture(args.mode, args.root, args.output)
        elif args.action == "report":
            line = report(args.mode, args.before, args.after, args.output)
        else:
            validate_access(args.mode, os.geteuid())
            before, after = _load(args.before), _load(args.after)
            checked = verify_report(_load(args.report), before, after)
            line = f"SG02_REPORT_VERIFY={'PASS' if checked else 'FAIL'} mode={args.mode}"
            if not checked:
                print(line)
                return 1
        print(line)
        return 0
    except (OSError, ValueError, TypeError, KeyError, OverflowError) as error:
        print(f"SG02_WORKFLOW=FAIL mode={args.mode} reason={type(error).__name__}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
