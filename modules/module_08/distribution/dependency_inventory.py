"""Conservative, read-only inventory of direct SG08 runtime dependencies.

This is not a legal opinion, an SBOM of the complete product, or a
vulnerability scanner. Unknown licensing metadata requires manual review.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata as metadata
import json
import re
from collections.abc import Callable, Sequence
from typing import Any

DIRECT_REQUIREMENTS: tuple[str, ...] = ("cryptography", "pydantic")
MAX_VALUE_LENGTH = 512
_SAFE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$")


def _text(value: object) -> str | None:
    """Normalize descriptive metadata without trusting control characters."""
    if not isinstance(value, str):
        return None
    normalized = value.strip()
    if not normalized or len(normalized) > MAX_VALUE_LENGTH:
        return None
    if any(ord(char) < 32 or ord(char) == 127 for char in normalized):
        return None
    return normalized


def _licenses(dist: metadata.Distribution) -> tuple[list[str], str | None]:
    """Extract asserted SPDX expression and legacy license classifiers."""
    info = dist.metadata
    expression = _text(info.get("License-Expression"))
    classifiers = sorted({
        item.removeprefix("License :: ").strip()
        for item in info.get_all("Classifier", [])
        if item.startswith("License :: ")
    })
    declarations = [f"Classifier: {item}" for item in classifiers]
    legacy = _text(info.get("License"))
    if legacy:
        declarations.append(f"Legacy: {legacy}")
    return declarations, expression


def inspect_dependencies(
    names: Sequence[str] = DIRECT_REQUIREMENTS,
    lookup: Callable[[str], metadata.Distribution] = metadata.distribution,
) -> dict[str, Any]:
    """Build a deterministic report; fail closed on missing licensing metadata."""
    if (not names or len(names) > 64 or len(set(names)) != len(names)
            or any(not _SAFE_NAME.fullmatch(name) for name in names)):
        raise ValueError("invalid dependency inventory scope")
    entries: list[dict[str, object]] = []
    issues: list[str] = []
    for name in sorted(names):
        try:
            dist = lookup(name)
        except metadata.PackageNotFoundError:
            issues.append(f"missing dependency: {name}")
            entries.append({"name": name, "status": "missing"})
            continue
        version = _text(dist.version)
        if version is None:
            issues.append(f"invalid version metadata: {name}")
        declarations, expression = _licenses(dist)
        if not expression and not declarations:
            issues.append(f"license metadata absent: {name}")
        entries.append({
            "name": name,
            "version": version,
            "license_expression": expression,
            "license_declarations": declarations,
            "status": "metadata_present" if expression or declarations else "review_required",
        })
    canonical = json.dumps(entries, sort_keys=True, separators=(",", ":"),
                           ensure_ascii=True).encode("ascii")
    return {
        "schema_version": 1,
        "scope": "direct_sg08_dependencies_only_not_legal_clearance",
        "entries": entries,
        "inventory_sha256": hashlib.sha256(canonical).hexdigest(),
        "issues": issues,
        "complete": not issues,
        "legal_review_required": True,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Read-only SG08 dependency metadata")
    parser.parse_args(argv)
    report = inspect_dependencies()
    print(json.dumps(report, sort_keys=True))
    return 0 if report["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
