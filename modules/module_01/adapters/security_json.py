"""Load bounded local JSON, without collecting or attesting security data."""
from __future__ import annotations

import json
import os
import stat
from pathlib import Path
from typing import Any

from ..models.security import SecurityDataError, SecuritySnapshot

MAX_BYTES = 128 * 1024


def _unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    data: dict[str, Any] = {}
    for key, value in pairs:
        if key in data:
            raise SecurityDataError("Duplicate JSON key")
        data[key] = value
    return data


def _bad_constant(value: str) -> None:
    raise SecurityDataError("Non-finite JSON number")


def load_security(path: Path, *, simulated: bool = False) -> SecuritySnapshot:
    """Read a regular file via no-follow, validating both origin and schema."""
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    try:
        fd = os.open(path, flags)
        try:
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                raise SecurityDataError("Security input must be a regular file")
            with os.fdopen(os.dup(fd), "rb") as stream:
                content = stream.read(MAX_BYTES + 1)
        finally:
            os.close(fd)
        if len(content) > MAX_BYTES:
            raise SecurityDataError("Security input exceeds size limit")
        raw = json.loads(content.decode("utf-8"), object_pairs_hook=_unique,
                         parse_constant=_bad_constant)
        return SecuritySnapshot.parse(raw, simulated=simulated)
    except (OSError, UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        raise SecurityDataError("Cannot read valid security JSON") from exc
