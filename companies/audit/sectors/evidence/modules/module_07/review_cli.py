"""SG07 standalone read-only review CLI (no connection to M00)."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .review import ReviewError, review_archives


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--before", type=Path, required=True)
    parser.add_argument("--after", type=Path, required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    parser.add_argument("--review-id", required=True)
    parser.add_argument("--suppressions", type=Path)
    args = parser.parse_args(argv)
    try:
        result = review_archives(
            args.before, args.after, args.output_root,
            args.review_id, args.suppressions,
        )
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(json.dumps({"status": "FAIL", "reason": str(exc)}, sort_keys=True))
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
