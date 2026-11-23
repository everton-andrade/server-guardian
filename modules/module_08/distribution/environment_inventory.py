"""Read-only installed-package inventory for commercial dependency review.

An inventory of the active Python environment, NOT a legal clearance or
complete product SBOM. It deliberately omits paths and personal metadata.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata as metadata
import json
import re
from collections.abc import Callable, Iterable, Sequence
from typing import Any

MAX_PACKAGES = 2048
MAX_TEXT = 300
_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$")


def _safe_text(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    text = value.strip()
    if not text or len(text) > MAX_TEXT:
        return None
    if any(ord(char) < 32 or ord(char) == 127 for char in text):
        return None
    return text


def _row(dist: metadata.Distribution) -> dict[str, str | None]:
    info = dist.metadata
    name = _safe_text(info.get("Name"))
    version = _safe_text(dist.version)
    expression = _safe_text(info.get("License-Expression"))
    legacy = _safe_text(info.get("License"))
    return {
        "name": name,
        "version": version,
        "license_expression": expression,
        "license_legacy": legacy,
    }


def inventory_environment(
    distributions: Iterable[metadata.Distribution] | None = None,
) -> dict[str, Any]:
    """Enumerate installed packages deterministically, bounded and without IO writes."""
    packages = metadata.distributions() if distributions is None else distributions
    rows: list[dict[str, str | None]] = []
    issues: list[str] = []
    seen: set[str] = set()
    for dist in packages:
        if len(rows) >= MAX_PACKAGES:
            issues.append("package limit exceeded")
            break
        row = _row(dist)
        name = row["name"]
        if name is None or not _NAME.fullmatch(name):
            issues.append("package with invalid name metadata")
            continue
        normalized = re.sub(r"[-_.]+", "-", name).lower()
        if normalized in seen:
            issues.append(f"duplicate installed distribution: {normalized}")
            continue
        seen.add(normalized)
        if row["version"] is None:
            issues.append(f"invalid version: {normalized}")
        if row["license_expression"] is None and row["license_legacy"] is None:
            issues.append(f"license metadata requires review: {normalized}")
        row["name"] = normalized
        rows.append(row)
    rows.sort(key=lambda row: str(row["name"]))
    canonical = json.dumps(rows, sort_keys=True, separators=(",", ":"),
                           ensure_ascii=True).encode("ascii")
    return {
        "schema_version": 1,
        "scope": "installed_python_environment_not_product_sbom",
        "packages": rows,
        "count": len(rows),
        "inventory_sha256": hashlib.sha256(canonical).hexdigest(),
        "issues": sorted(issues),
        "complete_metadata": not issues,
        "security_audit_complete": False,
        "legal_review_required": True,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Read-only installed Python package inventory")
    parser.parse_args(argv)
    result = inventory_environment()
    print(json.dumps(result, sort_keys=True))
    return 0 if result["complete_metadata"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
