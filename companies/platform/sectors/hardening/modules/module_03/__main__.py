"""SG03 read-only CLI: prints JSON; never invokes a broker."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from .adapters.inventory import parse_inventory
from .detectors.sysctl import read_value
from .evidence.serialize import serialize
from .planners.plan import create_plan
from .policies.catalog import CONTROLS

_MAX_INVENTORY = 2_000_000


def load_inventory(path: Path) -> dict[str, str | bool]:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > _MAX_INVENTORY:
        raise ValueError("Invalid inventory input")
    with path.open("rb") as stream:
        payload = stream.read(_MAX_INVENTORY + 1)
    if len(payload) > _MAX_INVENTORY:
        raise ValueError("Inventory too large")
    document: Any = json.loads(payload)
    return parse_inventory(document)


def main() -> int:
    parser = argparse.ArgumentParser(description="SG03 sysctl diagnostic (read-only)")
    parser.add_argument("--inventory", type=Path, required=True, help="SG02 inventory JSON")
    parser.add_argument("--proc-root", type=Path, default=Path("/proc/sys"))
    args = parser.parse_args()
    try:
        inventory = load_inventory(args.inventory)
        observations = {control.key: read_value(control.key, args.proc_root)
                        for control in CONTROLS}
        report = create_plan(inventory, observations)
    except (ValueError, OSError, UnicodeError, json.JSONDecodeError) as exc:
        print(f"SG03 diagnostic failed: {type(exc).__name__}", file=sys.stderr)
        return 2
    sys.stdout.buffer.write(serialize(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
