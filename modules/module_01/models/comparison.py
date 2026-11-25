"""Pure comparison of two SG01 security presentation snapshots."""
from __future__ import annotations

from dataclasses import dataclass

from .security import SecuritySnapshot


@dataclass(frozen=True)
class ControlChange:
    control_id: str
    before: str
    after: str
    assessment: str


@dataclass(frozen=True)
class Comparison:
    before: SecuritySnapshot
    after: SecuritySnapshot
    index_delta: int | None
    changes: tuple[ControlChange, ...]


def compare(before: SecuritySnapshot, after: SecuritySnapshot) -> Comparison:
    """Compare reported states; missing/inconclusive controls are not successes."""
    old = {item.control_id: item for item in before.findings}
    new = {item.control_id: item for item in after.findings}
    changes = []
    for control_id in sorted(old.keys() | new.keys()):
        previous = old.get(control_id)
        current = new.get(control_id)
        before_status = previous.status if previous else "not_reported"
        after_status = current.status if current else "not_reported"
        assessment = "unchanged"
        if "inconclusive" in (before_status, after_status) or "not_reported" in (
            before_status, after_status
        ):
            assessment = "inconclusive"
        elif before_status == "open" and after_status == "resolved":
            assessment = "improved_reported"
        elif before_status == "resolved" and after_status == "open":
            assessment = "regressed_reported"
        elif before_status != after_status:
            assessment = "inconclusive"
        changes.append(ControlChange(control_id, before_status, after_status, assessment))
    delta = None
    if before.index is not None and after.index is not None:
        delta = after.index - before.index
    return Comparison(before, after, delta, tuple(changes))
