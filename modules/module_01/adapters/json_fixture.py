"""Read an untrusted JSON fixture safely without invoking other modules."""
from __future__ import annotations

import json
import os
import stat
from pathlib import Path
from typing import Any

from ..models.dashboard import Dashboard, DashboardDataError

MAX_BYTES = 64 * 1024


def _reject_duplicates(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    obj: dict[str, Any] = {}
    for key, value in pairs:
        if key in obj:
            raise DashboardDataError("Duplicate JSON key")
        obj[key] = value
    return obj


def load_dashboard(path: Path) -> Dashboard:
    """Accept only bounded regular files; do not follow final-component symlinks."""
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    try:
        fd = os.open(path, flags)
        try:
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                raise DashboardDataError("Input must be a regular file")
            with os.fdopen(os.dup(fd), "rb") as stream:
                content = stream.read(MAX_BYTES + 1)
        finally:
            os.close(fd)
        if len(content) > MAX_BYTES:
            raise DashboardDataError("Input JSON exceeds size limit")
        payload = json.loads(content.decode("utf-8"), object_pairs_hook=_reject_duplicates)
        return Dashboard.from_dict(payload)
    except (OSError, UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        raise DashboardDataError("Cannot read valid dashboard JSON") from exc
