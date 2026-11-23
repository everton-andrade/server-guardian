"""Fail-closed SG03 release gate; no privileged system operations."""
from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from typing import Sequence


REQUIRED_FILES = (
    "baseline", "exchanges", "agent_pin", "broker_pin", "controller_pin",
)


def _run(command: Sequence[str], cwd: Path) -> bool:
    """Run a fixed tool command, returning its real exit status."""
    result = subprocess.run(  # noqa: S603 - fixed trusted command construction
        list(command), cwd=cwd, check=False, timeout=180,
    )
    return result.returncode == 0


def _static_tools() -> dict[str, bool]:
    return {
        name: importlib.util.find_spec(name) is not None
        for name in ("pytest", "flake8")
    }


def evaluate(root: Path, args: argparse.Namespace) -> dict[str, str]:
    """Check tests, static analysis, and independently verified E2E evidence."""
    statuses: dict[str, str] = {}
    packages = _static_tools()
    for name, command in (
        ("pytest", ("-m", "pytest", "-q", "modules/module_03/tests")),
        ("flake8", ("-m", "flake8", "--select=E9,F63,F7,F82",
                    "modules/module_03")),
    ):
        if not packages[name]:
            statuses[name] = "BLOCKED_TOOL_MISSING"
            continue
        try:
            statuses[name] = (
                "PASS" if _run((sys.executable, *command), root) else "FAIL"
            )
        except (OSError, subprocess.TimeoutExpired):
            statuses[name] = "ERROR"

    provided = [getattr(args, name) is not None for name in REQUIRED_FILES]
    if not all(provided) or not args.server_id or args.archive_dir is None:
        statuses["e2e"] = "BLOCKED_SIGNED_EVIDENCE_MISSING"
        return statuses

    command = [
        sys.executable, "-m", "modules.module_03.privileged_read.audit_store_cli",
    ]
    for name in REQUIRED_FILES:
        command.extend(("--" + name.replace("_", "-"), str(getattr(args, name))))
    command.extend(("--server-id", args.server_id,
                    "--archive-dir", str(args.archive_dir)))
    try:
        statuses["e2e"] = "PASS" if _run(command, root) else "FAIL"
    except (OSError, subprocess.TimeoutExpired):
        statuses["e2e"] = "ERROR"
    return statuses


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    for name in REQUIRED_FILES:
        parser.add_argument("--" + name.replace("_", "-"), type=Path)
    parser.add_argument("--server-id")
    parser.add_argument("--archive-dir", type=Path)
    args = parser.parse_args()
    if not (args.root / "modules/module_03").is_dir():
        parser.error("Root does not contain modules/module_03")
    statuses = evaluate(args.root.resolve(), args)
    approved = all(value == "PASS" for value in statuses.values())
    print(json.dumps({"sg03_release": "PASS" if approved else "BLOCKED",
                      "checks": statuses, "kernel_changes": False},
                     sort_keys=True, indent=2))
    return 0 if approved else 1


if __name__ == "__main__":
    raise SystemExit(main())
