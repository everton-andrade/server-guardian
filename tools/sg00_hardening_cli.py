"""Read-only entry point for preflight planning. Never applies changes."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from sg00_control_registry import Registry
from sg00_execution_policy import Preflight, evaluate
from sg00_hardening_contract import ContractError


def _load_document(path: Path) -> dict:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 16384:
        raise ContractError("Invalid preflight file")
    document = json.loads(path.read_text(encoding="utf-8"))
    if type(document) is not dict:
        raise ContractError("Invalid preflight JSON")
    return document


def main() -> int:
    parser = argparse.ArgumentParser(description="Module 00: preflight planning only")
    parser.add_argument("--registry", type=Path, required=True)
    parser.add_argument("--request", type=Path, required=True)
    args = parser.parse_args()
    try:
        decision = evaluate(Registry.from_file(args.registry),
                            Preflight.from_mapping(_load_document(args.request)))
    except (OSError, ValueError, TypeError) as exc:
        print(json.dumps({"decision": "deny", "reasons": [type(exc).__name__]}))
        return 2
    print(json.dumps({"decision": decision.decision.value,
                      "reasons": list(decision.reasons),
                      "execution_permitted": False}, sort_keys=True))
    return 0 if decision.approved else 2


if __name__ == "__main__":
    raise SystemExit(main())
