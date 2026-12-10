"""Canonical, unsigned diagnostic report serialization."""
from __future__ import annotations

import hashlib
import json
from typing import Any


def serialize(report: dict[str, Any]) -> bytes:
    return (json.dumps(report, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")


def sha256(report: dict[str, Any]) -> str:
    return hashlib.sha256(serialize(report)).hexdigest()
