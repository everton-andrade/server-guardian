"""Conservative baseline comparison without attribution claims."""

from __future__ import annotations

from typing import Any


def compare_manifests(before: dict[str, Any], after: dict[str, Any]) -> dict[str, Any]:
    """Compare snapshots; inconclusive entries never count as unchanged."""
    if not isinstance(before, dict) or not isinstance(after, dict):
        raise ValueError("Snapshots must be objects")
    if before.get("schema_version") != after.get("schema_version"):
        raise ValueError("Schema versions differ")
    if before.get("root") != after.get("root"):
        raise ValueError("Snapshot roots differ")
    old = before.get("records")
    new = after.get("records")
    if not isinstance(old, dict) or not isinstance(new, dict):
        raise ValueError("Invalid snapshot records")
    changes: dict[str, list[str]] = {key: [] for key in ("created", "removed", "modified", "unchanged", "indeterminate")}
    for path in sorted(old.keys() | new.keys()):
        a = old.get(path)
        b = new.get(path)
        if a is None:
            category = "created" if before.get("complete") and after.get("complete") and isinstance(b, dict) and b.get("status") == "collected" else "indeterminate"
        elif b is None:
            category = "removed" if before.get("complete") and after.get("complete") else "indeterminate"
        elif not isinstance(a, dict) or not isinstance(b, dict):
            category = "indeterminate"
        elif a.get("status") != "collected" or b.get("status") != "collected":
            category = "indeterminate"
        elif a == b:
            category = "unchanged"
        else:
            category = "modified"
        changes[category].append(path)
    return {"root": before["root"], "before_at": before.get("collected_at"),
            "after_at": after.get("collected_at"), "complete": bool(before.get("complete") and after.get("complete")),
            "changes": changes, "counts": {key: len(value) for key, value in changes.items()},
            "note": "Differences observed between snapshots; attribution requires Module 00 evidence."}
