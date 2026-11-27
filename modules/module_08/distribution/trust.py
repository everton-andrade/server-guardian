"""Pinned public-key registry; the pin must come from an independent channel."""

from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import stat
from pathlib import Path

from ..contracts.canonical import _object_no_duplicates, _reject_number

_MAX_REGISTRY_BYTES = 16384
_KEY_ID = re.compile(r"[a-z][a-z0-9_-]{0,63}\Z", re.ASCII)
_SHA256 = re.compile(r"[0-9a-f]{64}\Z", re.ASCII)
_BASE64URL = re.compile(r"[A-Za-z0-9_-]{43}\Z", re.ASCII)


def read_bounded_file(path: Path, *, limit: int) -> bytes:
    """Read a regular leaf file with O_NOFOLLOW and an enforced byte limit."""
    if type(limit) is not int or not 0 < limit <= 65536:
        raise ValueError("invalid size limit")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    flags |= getattr(os, "O_CLOEXEC", 0)
    fd = os.open(path, flags)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_size > limit:
            raise ValueError("not a regular bounded file")
        data = os.read(fd, limit + 1)
        if not 0 < len(data) <= limit:
            raise ValueError("empty or oversized file")
        return data
    finally:
        os.close(fd)


def load_trusted_keys(path: Path, *, expected_sha256: str) -> dict[str, bytes]:
    """Load strictly formatted public keys only after verifying a trusted pin.

    The caller MUST obtain expected_sha256 independently of this JSON file.
    A registry and fingerprint downloaded from the same untrusted source do
    not establish trust.
    """
    if type(expected_sha256) is not str or _SHA256.fullmatch(expected_sha256) is None:
        raise ValueError("expected_sha256 must be 64 lowercase hex characters")
    data = read_bounded_file(path, limit=_MAX_REGISTRY_BYTES)
    if hashlib.sha256(data).hexdigest() != expected_sha256:
        raise ValueError("trusted key registry fingerprint mismatch")
    try:
        value = json.loads(
            data.decode("utf-8", "strict"),
            object_pairs_hook=_object_no_duplicates,
            parse_float=_reject_number,
            parse_constant=_reject_number,
        )
        if type(value) is not dict or set(value) != {"schema_version", "keys"}:
            raise ValueError("invalid registry envelope")
        if type(value["schema_version"]) is not int or value["schema_version"] != 1:
            raise ValueError("unsupported registry version")
        keys = value["keys"]
        if type(keys) is not dict or not 1 <= len(keys) <= 32:
            raise ValueError("invalid key registry size")
        decoded: dict[str, bytes] = {}
        for key_id, encoded in keys.items():
            if type(key_id) is not str or _KEY_ID.fullmatch(key_id) is None:
                raise ValueError("invalid key identifier")
            if type(encoded) is not str or _BASE64URL.fullmatch(encoded) is None:
                raise ValueError("invalid public key encoding")
            raw = base64.urlsafe_b64decode(encoded + "=")
            if len(raw) != 32 or base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii") != encoded:
                raise ValueError("noncanonical public key")
            decoded[key_id] = raw
        return decoded
    except (UnicodeError, ValueError, TypeError, RecursionError) as exc:
        raise ValueError("invalid trusted key registry") from exc
