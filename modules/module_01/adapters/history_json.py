"""Load bounded history presentation JSON without following symlinks."""
from __future__ import annotations

import json
import os
import stat
from pathlib import Path
from typing import Any

from ..models.history import History, HistoryDataError

MAX_BYTES = 128 * 1024


def _unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise HistoryDataError("Duplicate history JSON key")
        result[key] = value
    return result


def _reject_constant(value: str) -> None:
    raise HistoryDataError("Non-finite history number")


def load_history(path: Path, *, simulated: bool = False) -> History:
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    try:
        fd = os.open(path, flags)
        try:
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                raise HistoryDataError("History must be a regular file")
            with os.fdopen(os.dup(fd), "rb") as stream:
                content = stream.read(MAX_BYTES + 1)
        finally:
            os.close(fd)
        if len(content) > MAX_BYTES:
            raise HistoryDataError("History file exceeds size limit")
        payload = json.loads(content.decode("utf-8"), object_pairs_hook=_unique,
                             parse_constant=_reject_constant)
        return History.parse(payload, simulated=simulated)
    except (OSError, UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        raise HistoryDataError("Cannot read valid history JSON") from exc
