"""Explicit unprivileged/privileged read-only /etc coverage validation."""

from __future__ import annotations

import argparse
import os
from pathlib import Path
from typing import Any

from .assurance import build_assurance
from .coverage_diagnostics import summarize_coverage
from .snapshot import collect_manifest


def validate_access(mode: str, uid: int) -> None:
    """Prevent accidentally comparing two runs at the same privilege level."""
    if mode not in {"standard", "privileged"}:
        raise ValueError("Invalid access mode")
    if (mode == "privileged") != (uid == 0):
        raise PermissionError("Requested mode does not match effective UID")


def evaluate(before: dict[str, Any], after: dict[str, Any]) -> dict[str, Any]:
    """Summarize coverage and observed drift with conservative conclusions."""
    assurance = build_assurance(before, after)
    first = summarize_coverage(before)
    second = summarize_coverage(after)
    return {
        "status": assurance["status"],
        "unchanged": assurance["unchanged_observed"],
        "modified": assurance["modified_observed"],
        "created": assurance["created_observed"],
        "removed": assurance["removed_observed"],
        "indeterminate": assurance["indeterminate_entries"],
        "inaccessible_before": first["inaccessible"],
        "inaccessible_after": second["inaccessible"],
        "walk_errors_before": first["walk_errors"],
        "walk_errors_after": second["walk_errors"],
        "truncated": bool(first["truncated"] or second["truncated"]),
    }


def format_result(mode: str, result: dict[str, Any]) -> str:
    """Produce one copyable final line without disclosing file paths."""
    keys = ("unchanged", "modified", "created", "removed", "indeterminate",
            "inaccessible_before", "inaccessible_after", "walk_errors_before",
            "walk_errors_after")
    if result["status"] not in {"PASS", "PARTIAL", "DRIFT"}:
        raise ValueError("Invalid result")
    if any(type(result[key]) is not int or result[key] < 0 for key in keys):
        raise ValueError("Invalid counters")
    details = " ".join(f"{key}={result[key]}" for key in keys)
    return f"SG02_ACCESS={result['status']} mode={mode} {details}"


def main() -> int:
    parser = argparse.ArgumentParser(description="Explicit read-only /etc validation")
    parser.add_argument("--mode", choices=("standard", "privileged"), required=True)
    parser.add_argument("--root", type=Path, default=Path("/etc"))
    args = parser.parse_args()
    try:
        validate_access(args.mode, os.geteuid())
        before = collect_manifest(args.root)
        after = collect_manifest(args.root)
        result = evaluate(before, after)
        print(format_result(args.mode, result))
        return 0 if result["status"] == "PASS" else 3
    except (OSError, ValueError, TypeError, KeyError) as error:
        print(f"SG02_ACCESS=FAIL mode={args.mode} reason={type(error).__name__}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
