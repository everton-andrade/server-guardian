"""Bounded external source contract reader. Does not collect or verify evidence."""
from __future__ import annotations

import json
import os
import stat
from pathlib import Path
from typing import Any

from ..models.source_contract import SourceContract, SourceContractError

MAX_BYTES = 128 * 1024


def _unique_keys(items: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in items:
        if key in result:
            raise SourceContractError("Duplicate JSON field")
        result[key] = value
    return result


def _reject_constant(_value: str) -> None:
    raise SourceContractError("Invalid JSON constant")


def load_source_contract(path: Path) -> SourceContract:
    """Read a regular file, without following symlinks and with a byte limit."""
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    try:
        fd = os.open(path, flags)
        try:
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                raise SourceContractError("Expected a regular JSON file")
            if os.fstat(fd).st_size > MAX_BYTES:
                raise SourceContractError("Source contract too large")
            with os.fdopen(os.dup(fd), "rb") as stream:
                raw = stream.read(MAX_BYTES + 1)
        finally:
            os.close(fd)
        if len(raw) > MAX_BYTES:
            raise SourceContractError("Source contract too large")
        payload = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_keys,
                             parse_constant=_reject_constant)
        return SourceContract.parse(payload)
    except (OSError, UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        raise SourceContractError("Cannot load SG01 source contract") from exc
