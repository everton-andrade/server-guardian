"""Bounded, read-only SG02 inventory JSON adapter; never invokes collectors."""
from __future__ import annotations

import json
import os
import stat
from pathlib import Path
from typing import Any

from ..models.inventory import Inventory, InventoryDataError

MAX_BYTES = 64 * 1024


def _unique_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise InventoryDataError("Duplicate JSON key")
        result[key] = value
    return result


def _reject_constant(value: str) -> None:
    raise InventoryDataError("Invalid JSON constant")


def load_inventory(path: Path, *, simulated: bool = False) -> Inventory:
    """Load SG02 schema 0.1 without following the input file symlink."""
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    try:
        fd = os.open(path, flags)
        try:
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                raise InventoryDataError("Inventory input must be a regular file")
            with os.fdopen(os.dup(fd), "rb") as stream:
                content = stream.read(MAX_BYTES + 1)
        finally:
            os.close(fd)
        if len(content) > MAX_BYTES:
            raise InventoryDataError("Inventory JSON too large")
        payload = json.loads(content.decode("utf-8"), object_pairs_hook=_unique_keys,
                             parse_constant=_reject_constant)
        return Inventory.parse(payload, origin="simulated" if simulated else "external_unverified")
    except (OSError, UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        raise InventoryDataError("Cannot read valid inventory JSON") from exc
