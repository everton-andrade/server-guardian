"""Deterministic local evidence digests; signing belongs to Module 00."""

from __future__ import annotations

import hashlib
import json
from typing import Any


def canonical_bytes(payload: dict[str, Any]) -> bytes:
    """Serialize JSON deterministically, rejecting non-finite numbers."""
    if not isinstance(payload, dict):
        raise ValueError("Evidence must be a JSON object")
    try:
        return json.dumps(payload, ensure_ascii=False, sort_keys=True,
                          separators=(",", ":"), allow_nan=False).encode("utf-8")
    except (TypeError, ValueError, UnicodeError) as error:
        raise ValueError("Evidence must be finite JSON") from error


def evidence_descriptor(payload: dict[str, Any]) -> dict[str, str | int]:
    """Build an unsigned descriptor for later authorized signing."""
    raw = canonical_bytes(payload)
    return {"algorithm": "sha256", "sha256": hashlib.sha256(raw).hexdigest(),
            "bytes": len(raw), "signature_status": "unsigned"}
