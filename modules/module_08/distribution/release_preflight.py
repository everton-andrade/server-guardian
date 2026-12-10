"""Verify an offline SG08 release before any installer sees its contents.

The supplied trust-registry digest must be obtained independently of release media.
This command never unpacks, installs, or executes release contents.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Sequence

from .release_signature import verify_signed_release
from .trust import load_trusted_keys


def check_release(
    bundle: Path,
    signature: Path,
    registry: Path,
    registry_sha256: str,
) -> dict[str, str | bool]:
    """Fail closed on any unreadable, untrusted or modified release artifact."""
    try:
        trusted = load_trusted_keys(registry, expected_sha256=registry_sha256)
        result = verify_signed_release(bundle, signature, trusted)
    except (OSError, ValueError, TypeError) as exc:
        return {
            "status": "rejected",
            "verified": False,
            "reason": type(exc).__name__,
        }
    return {
        "status": "verified" if result.valid else "rejected",
        "verified": result.valid,
        "reason": result.reason,
    }


def main(argv: Sequence[str] | None = None) -> int:
    """Return 0 only on successful validation; never install the ZIP."""
    parser = argparse.ArgumentParser(description="Verify an SG08 signed client ZIP")
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--signature", type=Path, required=True)
    parser.add_argument("--trusted-keys", type=Path, required=True)
    parser.add_argument("--keys-sha256", required=True)
    args = parser.parse_args(argv)
    outcome = check_release(
        args.bundle, args.signature, args.trusted_keys, args.keys_sha256,
    )
    print(json.dumps(outcome, sort_keys=True))
    return 0 if outcome["verified"] is True else 1


if __name__ == "__main__":
    raise SystemExit(main())
