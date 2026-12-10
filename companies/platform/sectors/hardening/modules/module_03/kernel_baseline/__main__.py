"""Standalone SG03 read-only kernel diagnostic (does not change main CLI)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .service import KernelBaselineService


def main() -> int:
    parser = argparse.ArgumentParser(description="Read-only kernel baseline")
    parser.add_argument(
        "--proc-root", type=Path, default=Path("/proc/sys"),
        help="procfs root or isolated test fixture directory",
    )
    args = parser.parse_args()
    try:
        result = KernelBaselineService(proc_root=args.proc_root).evaluate()
        print(json.dumps(result, sort_keys=True, indent=2))
    except (OSError, ValueError, TypeError) as exc:
        print(f"SG03_KERNEL_BASELINE_ERROR={type(exc).__name__}", file=sys.stderr)
        return 2
    return 0 if result["summary"]["FAIL"] == 0 and result["summary"]["ERROR"] == 0 and result["summary"]["INCONCLUSIVE"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
