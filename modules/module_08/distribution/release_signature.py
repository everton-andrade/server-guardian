"""Verify detached, offline SG08 component release attestations.

This module contains no signing capability or embedded trust anchor. The caller
must provide a release-specific trusted public key independently of the bundle.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import stat
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from .release_bundle import verify_bundle

_DOMAIN = b"SERVER-GUARDIAN-RELEASE-V1\x00"
_MAX_SIGNATURE_BYTES = 2048
_MAX_BUNDLE_BYTES = 64 * 1024 * 1024
_KEY_ID = re.compile(r"[a-z][a-z0-9_-]{0,63}\Z", re.ASCII)
_DIGEST = re.compile(r"[a-f0-9]{64}\Z", re.ASCII)
_SIGNATURE = re.compile(r"[A-Za-z0-9_-]{86}\Z", re.ASCII)
_FIELDS = {"schema_version", "kind", "key_id", "release_sha256", "signature"}


@dataclass(frozen=True)
class ReleaseSignatureResult:
    """Signed archive verification outcome; not permission to install."""

    valid: bool
    reason: str
    key_id: str | None = None


def _unique_pairs(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate json key")
        result[key] = value
    return result


def _reject_constant(_: str) -> None:
    raise ValueError("invalid JSON constant")


def _read_leaf(path: Path, limit: int) -> bytes:
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_size > limit:
            raise ValueError("unsafe file")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            raw = stream.read(limit + 1)
        if not raw or len(raw) > limit or len(raw) != info.st_size:
            raise ValueError("invalid file size")
        return raw
    finally:
        os.close(fd)


def _bundle_sha256(path: Path) -> str:
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or not 0 < info.st_size <= _MAX_BUNDLE_BYTES:
            raise ValueError("unsafe bundle")
        digest = hashlib.sha256()
        total = 0
        with os.fdopen(fd, "rb", closefd=False) as stream:
            for part in iter(lambda: stream.read(65536), b""):
                total += len(part)
                if total > _MAX_BUNDLE_BYTES:
                    raise ValueError("oversized bundle")
                digest.update(part)
        if total != info.st_size:
            raise ValueError("bundle changed")
        return digest.hexdigest()
    finally:
        os.close(fd)


def signed_release_payload(key_id: str, digest: str) -> bytes:
    """Canonical signed fields; public for the separate administrative issuer."""
    if type(key_id) is not str or _KEY_ID.fullmatch(key_id) is None:
        raise ValueError("invalid key identifier")
    if type(digest) is not str or _DIGEST.fullmatch(digest) is None:
        raise ValueError("invalid digest")
    fields = {
        "schema_version": 1,
        "kind": "sg08-client-component",
        "key_id": key_id,
        "release_sha256": digest,
    }
    return _DOMAIN + json.dumps(
        fields, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
    ).encode("ascii")


def verify_signed_release(
    bundle_path: Path,
    attestation_path: Path,
    trusted_release_keys: Mapping[str, bytes],
) -> ReleaseSignatureResult:
    """Require a valid bundle AND trusted detached signature (fail closed)."""
    try:
        raw = _read_leaf(attestation_path, _MAX_SIGNATURE_BYTES)
        document = json.loads(
            raw.decode("ascii", "strict"),
            object_pairs_hook=_unique_pairs,
            parse_constant=_reject_constant,
        )
        if type(document) is not dict or set(document) != _FIELDS:
            raise ValueError("invalid attestation fields")
        if type(document["schema_version"]) is not int or document["schema_version"] != 1:
            raise ValueError("unsupported attestation")
        if document["kind"] != "sg08-client-component":
            raise ValueError("incorrect release kind")
        key_id, expected, encoded = (
            document["key_id"], document["release_sha256"], document["signature"],
        )
        signed = signed_release_payload(key_id, expected)
        if type(encoded) is not str or _SIGNATURE.fullmatch(encoded) is None:
            raise ValueError("invalid signature encoding")
        signature = base64.urlsafe_b64decode(encoded + "==")
        if len(signature) != 64 or base64.urlsafe_b64encode(signature).rstrip(b"=").decode() != encoded:
            raise ValueError("noncanonical signature")
        if key_id not in trusted_release_keys:
            raise ValueError("untrusted release key")
        public = trusted_release_keys[key_id]
        if type(public) is not bytes or len(public) != 32:
            raise ValueError("invalid trusted key")
        Ed25519PublicKey.from_public_bytes(public).verify(signature, signed)
        if _bundle_sha256(bundle_path) != expected:
            raise ValueError("release digest mismatch")
        if not verify_bundle(bundle_path).passed:
            raise ValueError("release bundle invalid")
        return ReleaseSignatureResult(True, "verified", key_id)
    except (OSError, ValueError, UnicodeError, TypeError, InvalidSignature,
            RecursionError, OverflowError, KeyError) as exc:
        return ReleaseSignatureResult(False, type(exc).__name__)
