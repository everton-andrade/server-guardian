"""SG07 offline baseline CLI; remote collection awaits M00 contract."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .baseline import BaselineError, archive_originals, build_baseline, save_baseline, verify_files


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--log", type=Path, required=True)
    parser.add_argument("--server-id", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--inventory", type=Path)
    args = parser.parse_args()
    try:
        inventory = None
        if args.inventory is not None:
            inventory = json.loads(args.inventory.read_text(encoding="utf-8"))
            if not isinstance(inventory, dict):
                raise BaselineError("Inventory must be a JSON object")
        result = build_baseline(args.report, args.log, args.server_id, inventory)
        save_baseline(result, args.output)
        archive_originals(result, args.report, args.log, args.output)
        if not verify_files(result, args.report, args.log):
            raise BaselineError("Original files changed after capture")
        print("SG07_BASELINE=PARTIAL signed=no authorized=no")
        return 0
    except (OSError, ValueError, TypeError, KeyError) as error:
        print(f"SG07_BASELINE=FAIL reason={type(error).__name__}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
