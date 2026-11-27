"""Load a bounded, untrusted SG01 license display fixture."""
from __future__ import annotations

import json
import os
import stat
from pathlib import Path
from typing import Any

from ..models.license import LicenseDataError, LicenseSummary

MAX_BYTES = 16 * 1024


def _unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise LicenseDataError("Duplicate license JSON key")
        result[key] = value
    return result


def _reject_constant(value: str) -> None:
    raise LicenseDataError("Non-finite license number")


def load_license(path: Path, *, simulated: bool = False) -> LicenseSummary:
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    try:
        fd = os.open(path, flags)
        try:
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                raise LicenseDataError("License must be a regular file")
            with os.fdopen(os.dup(fd), "rb") as stream:
                content = stream.read(MAX_BYTES + 1)
        finally:
            os.close(fd)
        if len(content) > MAX_BYTES:
            raise LicenseDataError("License JSON exceeds size limit")
        payload = json.loads(content.decode("utf-8"), object_pairs_hook=_unique,
                             parse_constant=_reject_constant)
        return LicenseSummary.parse(payload, simulated=simulated)
    except (OSError, UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        raise LicenseDataError("Cannot read valid license JSON") from exc
