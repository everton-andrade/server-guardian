"""Local read-only smoke-test CLI. Does not integrate with Module 00."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

from .compatibility import collect_compatibility
from .consolidated import collect_consolidated
from .evidence import evidence_descriptor
from .comparison import compare_manifests
from .environment import collect_environment
from .inventory import collect_inventory
from .network import collect_network
from .services_packages import collect_services_packages
from .snapshot import collect_manifest
from .security import collect_security


def _save_exclusive(path: Path, payload: dict[str, Any]) -> None:
    data = (json.dumps(payload, sort_keys=True, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(data)


def main() -> int:
    parser = argparse.ArgumentParser(description="Server Guardian Module 02 (read-only)")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("inventory")
    sub.add_parser("environment")
    sub.add_parser("network")
    sub.add_parser("services")
    sub.add_parser("security")
    sub.add_parser("compatibility")
    sub.add_parser("consolidated")
    sub.add_parser("evidence")
    snap = sub.add_parser("snapshot")
    snap.add_argument("--root", type=Path, default=Path("/etc"))
    snap.add_argument("--output", type=Path, required=True)
    diff = sub.add_parser("compare")
    diff.add_argument("before", type=Path)
    diff.add_argument("after", type=Path)
    try:
        args = parser.parse_args()
        if args.command == "inventory":
            result = collect_inventory()
        elif args.command == "environment":
            result = collect_environment()
        elif args.command == "network":
            result = collect_network()
        elif args.command == "services":
            result = collect_services_packages()
        elif args.command == "security":
            result = collect_security()
        elif args.command == "compatibility":
            result = collect_compatibility()
        elif args.command in ("consolidated", "evidence"):
            report = collect_consolidated()
            result = ({"inventory": report, "descriptor": evidence_descriptor(report)}
                      if args.command == "evidence" else report)
        elif args.command == "snapshot":
            result = collect_manifest(args.root)
            _save_exclusive(args.output, result)
            print(f"Snapshot saved to {args.output}")
            return 0 if result["complete"] else 3
        else:
            if args.before.stat().st_size > 20_000_000 or args.after.stat().st_size > 20_000_000:
                raise ValueError("Snapshot input exceeds limit")
            before = json.loads(args.before.read_text(encoding="utf-8"))
            after = json.loads(args.after.read_text(encoding="utf-8"))
            result = compare_manifests(before, after)
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0
    except (OSError, ValueError, TypeError, json.JSONDecodeError) as error:
        print(f"Module 02 failed: {type(error).__name__}: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
