"""Identity provisioning and Ed25519 signatures (private data stays local)."""
from __future__ import annotations

import base64
import binascii
import json
import os
import stat
from pathlib import Path
from uuid import UUID, uuid4

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)
from cryptography.hazmat.primitives.serialization import (
    Encoding, NoEncryption, PrivateFormat, PublicFormat,
)


def _b64(value: bytes) -> str:
    return base64.b64encode(value).decode("ascii")


def _decode(value: str) -> bytes:
    return base64.b64decode(value, validate=True)


def prepare_directory(path: Path) -> None:
    if path.is_symlink():
        raise ValueError("State directory cannot be a symlink")
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    if not path.is_dir() or path.is_symlink():
        raise ValueError("Invalid state directory")
    path.chmod(0o700)


def write_new(path: Path, content: bytes, mode: int = 0o600) -> None:
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, mode)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
    except BaseException:
        path.unlink(missing_ok=True)
        raise


def identity_create(state: Path, role: str) -> dict[str, str]:
    if role not in ("controller", "agent"):
        raise ValueError("Invalid role")
    prepare_directory(state)
    private_path = state / "private.key"
    if private_path.exists():
        raise FileExistsError("Identity already initialized; refusing overwrite")
    key = Ed25519PrivateKey.generate()
    write_new(state / "private.key", key.private_bytes(
        Encoding.Raw, PrivateFormat.Raw, NoEncryption()
    ))
    document = {
        "id": str(uuid4()),
        "role": role,
        "public_key": _b64(key.public_key().public_bytes(
            Encoding.Raw, PublicFormat.Raw
        )),
    }
    write_new(state / "identity.json", json.dumps(document, sort_keys=True).encode())
    return document


def read_public(path: Path, expected_role: str) -> dict[str, str]:
    obj = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(obj, dict) or set(obj) != {"id", "role", "public_key"}:
        raise ValueError("Invalid identity document")
    if obj["role"] != expected_role:
        raise ValueError("Wrong identity role")
    UUID(obj["id"])
    if len(_decode(obj["public_key"])) != 32:
        raise ValueError("Invalid Ed25519 public key")
    return obj


def read_private(state: Path) -> Ed25519PrivateKey:
    path = state / "private.key"
    if path.is_symlink() or stat.S_IMODE(path.stat().st_mode) & 0o077:
        raise PermissionError("Private key permissions must be 0600")
    key_data = path.read_bytes()
    if len(key_data) != 32:
        raise ValueError("Invalid private key length")
    return Ed25519PrivateKey.from_private_bytes(key_data)


def sign(payload: bytes, state: Path) -> str:
    return _b64(read_private(state).sign(payload))


def verify(payload: bytes, signature: str, public_doc: dict[str, str]) -> bool:
    try:
        Ed25519PublicKey.from_public_bytes(_decode(public_doc["public_key"])).verify(
            _decode(signature), payload
        )
        return True
    except (InvalidSignature, ValueError, binascii.Error):
        return False
