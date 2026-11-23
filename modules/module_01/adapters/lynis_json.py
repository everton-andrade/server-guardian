"""Read-only, bounded loader for SG01 Lynis display snapshots."""
from __future__ import annotations
import json
import os
import stat
from pathlib import Path
from typing import Any
from ..models.lynis import LynisDataError, LynisSnapshot

MAX_BYTES = 32 * 1024

def _unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise LynisDataError("Duplicate JSON key")
        result[key] = value
    return result

def _constant(value: str) -> None:
    raise LynisDataError("Invalid JSON constant")

def load_lynis(path: Path, *, simulated: bool = False) -> LynisSnapshot:
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    try:
        fd = os.open(path, flags)
        try:
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                raise LynisDataError("Input is not a regular file")
            with os.fdopen(os.dup(fd), "rb") as stream:
                content = stream.read(MAX_BYTES + 1)
        finally:
            os.close(fd)
        if len(content) > MAX_BYTES:
            raise LynisDataError("Input exceeds size limit")
        payload = json.loads(content.decode("utf-8"), object_pairs_hook=_unique, parse_constant=_constant)
        return LynisSnapshot.parse(payload, simulated=simulated)
    except (OSError, UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        raise LynisDataError("Cannot read Lynis presentation JSON") from exc
