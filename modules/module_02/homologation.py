"""Read-only Ubuntu 22.04 acceptance checks with conservative conclusions."""

from __future__ import annotations

import argparse
import tempfile
from pathlib import Path
from typing import Any, Callable

from .assurance import build_assurance, format_assurance
from .comparison import compare_manifests
from .coverage_diagnostics import format_coverage
from .inventory import collect_inventory
from .snapshot import collect_manifest


def _target_supported() -> bool:
    observations = collect_inventory()["observations"]
    return (
        observations["distribution"]["value"] == "ubuntu"
        and observations["version"]["value"] == "22.04"
        and observations["distribution"]["status"] == "collected"
        and observations["version"]["status"] == "collected"
    )


def _fixture_comparison() -> bool:
    """Exercise creation/modification/removal without touching system files."""
    with tempfile.TemporaryDirectory(prefix="sg02-acceptance-") as location:
        root = Path(location)
        (root / "modified").write_bytes(b"old")
        (root / "removed").write_bytes(b"remove")
        before = collect_manifest(root)
        (root / "modified").write_bytes(b"new")
        (root / "removed").unlink()
        (root / "created").write_bytes(b"create")
        after = collect_manifest(root)
        result = compare_manifests(before, after)
        return bool(
            result["complete"]
            and result["changes"]["created"] == ["created"]
            and result["changes"]["removed"] == ["removed"]
            and result["changes"]["modified"] == ["modified"]
            and not result["changes"]["indeterminate"]
        )


def _coverage(before: dict[str, Any], after: dict[str, Any]) -> str:
    """Never describe partial coverage as proof of no changes."""
    result = compare_manifests(before, after)
    if not result["complete"]:
        return "PARTIAL"
    if any(result["changes"][category] for category in ("created", "removed", "modified", "indeterminate")):
        return "DRIFT"
    return "COMPLETE"


def _check(name: str, check: Callable[[], bool]) -> bool:
    try:
        success = check()
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"FAIL {name}: {type(error).__name__}")
        return False
    print(f"{'PASS' if success else 'FAIL'} {name}")
    return success


def main() -> int:
    parser = argparse.ArgumentParser(description="Read-only VM acceptance check")
    parser.add_argument("--root", type=Path, default=Path("/etc"),
                        help="directory whose files will be checked twice, read-only")
    args = parser.parse_args()
    checks = (
        _check("ubuntu_2204", _target_supported),
        _check("fixture_before_after", _fixture_comparison),
    )
    if not all(checks):
        print(f"SG02_HOMOLOGATION=FAIL checks={sum(checks)}/2 snapshot=NOT_RUN")
        return 1
    try:
        before = collect_manifest(args.root)
        after = collect_manifest(args.root)
        print(format_coverage("before", before))
        print(format_coverage("after", after))
        coverage = _coverage(before, after)
        print(format_assurance(build_assurance(before, after)))
        print(f"{'PASS' if coverage == 'COMPLETE' else 'WARN'} etc_snapshot ({coverage})")
    except (OSError, ValueError, TypeError, KeyError) as error:
        print(f"FAIL etc_snapshot: {type(error).__name__}")
        print("SG02_HOMOLOGATION=FAIL checks=2/3 snapshot=ERROR")
        return 1
    if coverage == "COMPLETE":
        print("SG02_HOMOLOGATION=PASS checks=3/3 snapshot=COMPLETE")
        return 0
    print(f"SG02_HOMOLOGATION=PARTIAL checks=2/3 snapshot={coverage}")
    return 3


if __name__ == "__main__":
    raise SystemExit(main())
