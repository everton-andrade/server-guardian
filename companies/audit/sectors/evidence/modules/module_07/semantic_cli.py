"""Offline semantic inspection entrypoint for archived Lynis baselines."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Sequence

from .semantic_audit import SemanticAuditError, export_inspection, inspect_archive


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="SG07 offline semantic consistency")
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--output-root", type=Path)
    parser.add_argument("--inspection-id")
    args = parser.parse_args(argv)
    if bool(args.output_root) != bool(args.inspection_id):
        parser.error("--output-root and --inspection-id must be supplied together")
    try:
        if args.output_root is None:
            report = inspect_archive(args.archive)
        else:
            report = export_inspection(args.archive, args.output_root, args.inspection_id)
        print(json.dumps(report, ensure_ascii=False, sort_keys=True))
        return 0 if report.get("semantic_consistency") == "PASS" else 2
    except (SemanticAuditError, OSError, ValueError, KeyError, TypeError) as exc:
        print(json.dumps({"status": "FAIL", "reason": str(exc)}, sort_keys=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
