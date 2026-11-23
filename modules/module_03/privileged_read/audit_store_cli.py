"""Verify SG00 readings and archive output without changing kernel state."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from .archive import ArchiveError, archive_report, validate_archive
from .assessment import SignedExchange, assess_authenticated
from .audit_cli import _decode, _read_json


def _exchanges(path: Path) -> dict[str, SignedExchange]:
    items = _read_json(path)
    if set(items) != {"fs.protected_hardlinks", "fs.protected_symlinks"}:
        raise ValueError("Both protected sysctl exchanges are required")
    result: dict[str, SignedExchange] = {}
    for key, item in items.items():
        if type(item) is not dict or set(item) != {"request_b64", "response_b64"}:
            raise ValueError("Invalid exchange")
        result[key] = SignedExchange(
            _decode(item["request_b64"]), _decode(item["response_b64"])
        )
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", required=True, type=Path)
    parser.add_argument("--exchanges", required=True, type=Path)
    parser.add_argument("--agent-pin", required=True, type=Path)
    parser.add_argument("--broker-pin", required=True, type=Path)
    parser.add_argument("--controller-pin", required=True, type=Path)
    parser.add_argument("--server-id", required=True)
    parser.add_argument("--archive-dir", required=True, type=Path)
    args = parser.parse_args()
    try:
        report = assess_authenticated(
            _read_json(args.baseline), _exchanges(args.exchanges),
            agent_pin=_read_json(args.agent_pin),
            broker_pin=_read_json(args.broker_pin),
            controller_pin=_read_json(args.controller_pin),
            expected_server_id=args.server_id,
        )
        if report["e2e_status"] != "VERIFIED":
            print(json.dumps({"status": "INCOMPLETE", "archived": False}))
            return 3
        directory = archive_report(report, args.archive_dir)
        validation: dict[str, Any] = validate_archive(directory)
    except (OSError, ValueError, TypeError, KeyError, ArchiveError) as exc:
        print(json.dumps({"status": "ERROR", "reason": type(exc).__name__,
                          "archived": False}))
        return 2
    print(json.dumps({"status": "ARCHIVED", "path": str(directory),
                      "integrity": validation}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
