"""Deterministic JSON serialization for future signature verification."""

from __future__ import annotations

import json
from typing import Any

from pydantic import BaseModel


def canonical_json(value: BaseModel, *, omit_signature: bool = False) -> bytes:
    """Encode a model with stable field ordering and no ambiguous floats.

    This function does NOT authenticate or verify a signature. Both peers
    must agree on this canonicalization profile before using Ed25519.
    """
    excluded = {"signature"} if omit_signature else None
    payload: Any = value.model_dump(mode="json", exclude=excluded)
    return json.dumps(
        payload, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False,
    ).encode("utf-8")
