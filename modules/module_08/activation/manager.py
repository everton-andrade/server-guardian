"""Offline activation workflow, isolated from operational authorization."""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Mapping

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from ..crypto.verifier import verify_license
from .contracts import (
    ActivationRequest,
    SignedActivation,
    activation_signing_bytes,
    decode_signature,
    encode_request,
    parse_activation,
)
from .storage import StorageConflictError, read_artifact, store_once


class ActivationStatus(str, Enum):
    """Stable validation results; they do not authorize any Linux operation."""

    VALID = "valid"
    INVALID_LICENSE = "invalid_license"
    INVALID_ACTIVATION = "invalid_activation"
    UNKNOWN_ISSUER = "unknown_issuer"
    INVALID_SIGNATURE = "invalid_signature"
    INSTALLATION_MISMATCH = "installation_mismatch"
    LICENSE_MISMATCH = "license_mismatch"
    STORAGE_ERROR = "storage_error"


@dataclass(frozen=True)
class ActivationResult:
    """Cryptographic activation assessment, not an entitlement decision."""

    status: ActivationStatus
    license_id: str | None = None
    installation_id: str | None = None
    activation_id: str | None = None

    @property
    def activated(self) -> bool:
        return self.status is ActivationStatus.VALID


def get_or_create_installation_id(identity_path: Path) -> str:
    """Create independent random persistent ID, or validate its prior state."""
    path = Path(identity_path)
    try:
        return _decode_identity(read_artifact(path))
    except FileNotFoundError:
        pass
    identity = "sg08-" + uuid.uuid4().hex
    payload = json.dumps({"schema_version": 1, "installation_id": identity},
                         sort_keys=True, separators=(",", ":")).encode("ascii")
    try:
        stored = store_once(path, payload)
    except StorageConflictError:
        return _decode_identity(read_artifact(path))
    return _decode_identity(stored)


def _decode_identity(raw: bytes) -> str:
    """Require exact, canonical owner-generated installation identity encoding."""
    try:
        value = json.loads(raw.decode("ascii"))
        if type(value) is not dict or set(value) != {"schema_version", "installation_id"}:
            raise ValueError("invalid installation identity")
        if type(value["schema_version"]) is not int or value["schema_version"] != 1:
            raise ValueError("invalid installation identity version")
        identity = value["installation_id"]
        ActivationRequest(schema_version=1, license_id="license-00000001", installation_id=identity)
        expected = json.dumps(value, sort_keys=True, separators=(",", ":")).encode("ascii")
        if expected != raw:
            raise ValueError("noncanonical identity")
    except (UnicodeError, TypeError, ValueError, KeyError) as exc:
        raise ValueError("invalid installation identity") from exc
    return identity


def create_activation_request(
    license_document: bytes,
    trusted_keys: Mapping[str, bytes],
    identity_path: Path,
) -> bytes:
    """Authenticate a paid license before generating a non-secret request."""
    verification = verify_license(license_document, trusted_keys)
    if not verification.authenticated or verification.license is None:
        raise ValueError("license must authenticate before activation request")
    installation_id = get_or_create_installation_id(identity_path)
    request = ActivationRequest(
        schema_version=1,
        license_id=verification.license.payload.license_id,
        installation_id=installation_id,
    )
    return encode_request(request)


def verify_activation(
    license_document: bytes,
    activation_document: bytes,
    trusted_keys: Mapping[str, bytes],
    installation_id: str,
) -> ActivationResult:
    """Authenticate issuer, license linkage and local installation linkage."""
    verification = verify_license(license_document, trusted_keys)
    if not verification.authenticated or verification.license is None:
        return ActivationResult(ActivationStatus.INVALID_LICENSE)
    try:
        request = ActivationRequest(
            schema_version=1,
            license_id=verification.license.payload.license_id,
            installation_id=installation_id,
        )
        activation = parse_activation(activation_document)
    except ValueError:
        return ActivationResult(ActivationStatus.INVALID_ACTIVATION)
    payload = activation.payload
    if payload.license_id != request.license_id:
        return ActivationResult(ActivationStatus.LICENSE_MISMATCH)
    if payload.installation_id != request.installation_id:
        return ActivationResult(ActivationStatus.INSTALLATION_MISMATCH)
    key_raw = trusted_keys.get(payload.issuer_key_id)
    if type(key_raw) is not bytes or len(key_raw) != 32:
        return ActivationResult(ActivationStatus.UNKNOWN_ISSUER)
    try:
        signature = decode_signature(activation.signature)
        Ed25519PublicKey.from_public_bytes(key_raw).verify(
            signature, activation_signing_bytes(activation),
        )
    except (InvalidSignature, ValueError, TypeError):
        return ActivationResult(ActivationStatus.INVALID_SIGNATURE)
    return ActivationResult(
        ActivationStatus.VALID,
        license_id=payload.license_id,
        installation_id=payload.installation_id,
        activation_id=payload.activation_id,
    )


def import_activation(
    license_document: bytes,
    activation_document: bytes,
    trusted_keys: Mapping[str, bytes],
    identity_path: Path,
    activation_path: Path,
) -> ActivationResult:
    """Verify first; persist only a valid activation, without overwriting."""
    try:
        installation_id = _decode_identity(read_artifact(identity_path))
    except (OSError, ValueError):
        return ActivationResult(ActivationStatus.STORAGE_ERROR)
    result = verify_activation(
        license_document, activation_document, trusted_keys, installation_id,
    )
    if not result.activated:
        return result
    try:
        store_once(activation_path, activation_document)
    except (OSError, ValueError):
        return ActivationResult(ActivationStatus.STORAGE_ERROR)
    return result


def check_stored_activation(
    license_document: bytes,
    trusted_keys: Mapping[str, bytes],
    identity_path: Path,
    activation_path: Path,
) -> ActivationResult:
    """Read back and reauthenticate storage on every check."""
    try:
        identity = _decode_identity(read_artifact(identity_path))
        activation = read_artifact(activation_path)
    except (OSError, ValueError):
        return ActivationResult(ActivationStatus.STORAGE_ERROR)
    return verify_activation(license_document, activation, trusted_keys, identity)
