"""Constrained JSON parser and deterministic license signing bytes."""

from __future__ import annotations

import json
from typing import Any

from .license_models import SignedLicense

MAX_LICENSE_BYTES = 65536


class UnsupportedVersionError(ValueError):
    """A well-formed envelope uses a contract version not implemented here."""

DOMAIN_PREFIX = b"SERVER-GUARDIAN-LICENSE-V1\x00"


def _object_no_duplicates(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON property")
        result[key] = value
    return result


def _reject_number(value: str) -> None:
    raise ValueError("floating-point numbers are prohibited")


def parse_document(document: bytes) -> SignedLicense:
    """Parse untrusted bytes without JSON extensions or coercion."""
    if not isinstance(document, bytes):
        raise ValueError("license document must be bytes")
    if not document or len(document) > MAX_LICENSE_BYTES:
        raise ValueError("invalid license document size")
    try:
        value = json.loads(
            document.decode("utf-8", errors="strict"),
            object_pairs_hook=_object_no_duplicates,
            parse_float=_reject_number,
            parse_constant=_reject_number,
        )
        if (
            isinstance(value, dict)
            and type(value.get("schema_version")) is int
            and value["schema_version"] != 1
        ):
            raise UnsupportedVersionError("unsupported license schema version")
        license_doc = SignedLicense.model_validate(value)
    except UnsupportedVersionError:
        raise
    except (UnicodeError, ValueError, TypeError, RecursionError) as exc:
        raise ValueError("invalid license document") from exc
    return license_doc


def signing_bytes(license_doc: SignedLicense) -> bytes:
    """Generate the exact bytes authenticated by the signature."""
    protected = {
        "schema_version": license_doc.schema_version,
        "payload": license_doc.payload.model_dump(mode="json"),
    }
    canonical = json.dumps(
        protected,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
        allow_nan=False,
    ).encode("ascii")
    return DOMAIN_PREFIX + canonical
