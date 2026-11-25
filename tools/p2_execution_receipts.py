"""M00: broker-attested, fixed-fixture P2 execution receipts (opt-in).

This module does not enable writes outside the existing P2 laboratory fixture.
It does not modify the running socket service or the SG02 Agent.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import stat
from typing import Any
from uuid import UUID

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey

DOMAIN = b"server-guardian/sg02/broker-receipt/v1\0"
ISSUER = "sg00.privileged-broker.v1"
KEY_NAME = "p2-receipt-signing.key"
PUB_NAME = "p2-receipt-public.json"
FIXTURE_RELATIVE = Path("fixtures/control.txt")
FIELDS = frozenset({"schema", "issuer", "transaction_id", "authorization_id",
                    "controller_id", "server_id", "path", "operation",
                    "before_sha256", "after_sha256", "outcome", "signature"})


class ReceiptDenied(ValueError):
    """The execution cannot be attested."""


def _canonical(value: dict[str, Any]) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode("utf-8")


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _read_safe_file(path: Path, *, owner: int | None = None) -> bytes:
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        info = os.fstat(descriptor)
        if not stat.S_ISREG(info.st_mode) or info.st_size > 8192:
            raise ReceiptDenied("Untrusted regular file")
        if owner is not None and (info.st_uid != owner or info.st_mode & 0o077):
            raise ReceiptDenied("Unsafe key permissions")
        with os.fdopen(os.dup(descriptor), "rb") as stream:
            return stream.read(8193)
    finally:
        os.close(descriptor)


def initialize_key(root: Path, *, require_root: bool = True) -> dict[str, str]:
    """Explicit one-time key initialization, never replaces an existing key."""
    if require_root and os.geteuid() != 0:
        raise ReceiptDenied("Root required")
    info = root.lstat()
    if not stat.S_ISDIR(info.st_mode) or (require_root and
            (info.st_uid != 0 or stat.S_IMODE(info.st_mode) != 0o700)):
        raise ReceiptDenied("Unsafe broker state")
    key_path = root / KEY_NAME
    private_key = Ed25519PrivateKey.generate()
    raw = private_key.private_bytes(serialization.Encoding.Raw,
                                    serialization.PrivateFormat.Raw,
                                    serialization.NoEncryption())
    fd = os.open(key_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        os.write(fd, raw)
        os.fsync(fd)
    finally:
        os.close(fd)
    public_key = private_key.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    return {"schema": "sg00.p2-receipt-public.v1",
            "public_key": base64.b64encode(public_key).decode("ascii")}


def public_identity(root: Path, *, require_root: bool = True) -> dict[str, str]:
    """Read only the public half; distribution must use a trusted pinning step."""
    raw = _read_safe_file(root / KEY_NAME, owner=0 if require_root else None)
    if len(raw) != 32:
        raise ReceiptDenied("Invalid broker signing key")
    key = Ed25519PrivateKey.from_private_bytes(raw)
    public = key.public_key().public_bytes(serialization.Encoding.Raw,
                                           serialization.PublicFormat.Raw)
    return {"schema": "sg00.p2-receipt-public.v1",
            "public_key": base64.b64encode(public).decode("ascii")}


def _signed_document(root: Path, unsigned: dict[str, Any], *,
                     require_root: bool) -> dict[str, Any]:
    raw = _read_safe_file(root / KEY_NAME, owner=0 if require_root else None)
    if len(raw) != 32:
        raise ReceiptDenied("Invalid broker signing key")
    signature = Ed25519PrivateKey.from_private_bytes(raw).sign(DOMAIN + _canonical(unsigned))
    return {**unsigned, "signature": base64.b64encode(signature).decode("ascii")}


def _journal_row(root: Path, txid: str) -> tuple[str, str, str]:
    uri = f"file:{root / 'transactions.sqlite3'}?mode=ro"
    with sqlite3.connect(uri, uri=True, timeout=5) as db:
        row = db.execute("SELECT status,before_sha,after_sha FROM transactions WHERE id=?",
                         (txid,)).fetchone()
    if row is None or len(row) != 3:
        raise ReceiptDenied("Transaction not found")
    return row


def attest_success(root: Path, request: dict[str, Any], result: dict[str, Any], *,
                   require_root: bool = True) -> dict[str, Any]:
    """Attest only a successful *already executed* P2 lab fixture transaction.

    Caller MUST be the root broker's post-authorization/post-execution path.
    Never expose this to clients as an arbitrary signing endpoint.
    """
    if require_root and os.geteuid() != 0:
        raise ReceiptDenied("Root required")
    if (request.get("action") != "apply" or result.get("action") != "apply"
            or result.get("status") != "success" or request.get("txid") != result.get("txid")
            or request.get("payload") not in {"lab_alpha", "lab_beta"}):
        raise ReceiptDenied("Not a successful apply")
    txid = request["txid"]
    for name in ("txid", "request_id", "controller_id", "server_id"):
        raw = request[name]
        if not isinstance(raw, str) or str(UUID(raw)) != raw:
            raise ReceiptDenied("Invalid identifier")
    status, before_hash, after_hash = _journal_row(root, txid)
    if status != "success":
        raise ReceiptDenied("Uncommitted transaction")
    expected_data = (b"broker=alpha\n" if request["payload"] == "lab_alpha"
                     else b"broker=beta\n")
    if after_hash != _sha(expected_data):
        raise ReceiptDenied("Transaction does not match authorized payload")
    target = root / FIXTURE_RELATIVE
    if _sha(_read_safe_file(target)) != after_hash:
        raise ReceiptDenied("Post-image mismatch")
    if any(not isinstance(value, str) or len(value) != 64 or
           any(c not in "0123456789abcdef" for c in value)
           for value in (before_hash, after_hash)):
        raise ReceiptDenied("Invalid journal digest")
    unsigned = {"schema": 1, "issuer": ISSUER, "transaction_id": txid,
                "authorization_id": request["request_id"],
                "controller_id": request["controller_id"],
                "server_id": request["server_id"],
                "path": str(target), "operation": "modify",
                "before_sha256": before_hash, "after_sha256": after_hash,
                "outcome": "verified_success"}
    return _signed_document(root, unsigned, require_root=require_root)


def verify_receipt(receipt: Any, pinned_public: dict[str, str],
                   expected: dict[str, str]) -> bool:
    """Independently verify receipt and its expected authorization/scope."""
    if not isinstance(receipt, dict) or set(receipt) != FIELDS:
        return False
    try:
        if (type(receipt["schema"]) is not int or receipt["schema"] != 1
                or receipt["issuer"] != ISSUER or receipt["outcome"] != "verified_success"
                or receipt["operation"] != "modify"
                or set(expected) != FIELDS - {"schema", "issuer", "outcome", "signature"}
                or any(receipt[key] != value for key, value in expected.items())
                or pinned_public.get("schema") != "sg00.p2-receipt-public.v1"):
            return False
        for name in ("transaction_id", "authorization_id", "controller_id", "server_id"):
            if str(UUID(receipt[name])) != receipt[name]:
                return False
        for name in ("before_sha256", "after_sha256"):
            value = receipt[name]
            if not isinstance(value, str) or len(value) != 64 or any(c not in "0123456789abcdef" for c in value):
                return False
        key = base64.b64decode(pinned_public["public_key"], validate=True)
        signature = base64.b64decode(receipt["signature"], validate=True)
        if len(key) != 32 or len(signature) != 64:
            return False
        unsigned = {k: v for k, v in receipt.items() if k != "signature"}
        Ed25519PublicKey.from_public_bytes(key).verify(signature, DOMAIN + _canonical(unsigned))
        return True
    except (ValueError, TypeError, KeyError, InvalidSignature):
        return False


def execute_attested(body: bytes, *, root: Path | None = None,
                     require_root: bool = True) -> dict[str, Any]:
    """Optional gateway: signed P2 request -> fixed broker -> verified receipt.

    Existing P2 socket gateway remains unchanged. This entry is for explicit
    staging; it does not expose a new privileged socket or remote command.
    """
    from p2_privileged_broker import STATE, execute
    from p2_signed_policy import authorize

    state = STATE if root is None else root
    if require_root and state != STATE:
        raise ReceiptDenied("Alternate root forbidden")
    request = authorize(body, state, require_root=require_root)
    if request["action"] != "apply":
        raise ReceiptDenied("Attested gateway permits apply only")
    result = execute(request["action"], txid=request["txid"],
                     payload=request["payload"], root=state,
                     require_root=require_root)
    receipt = attest_success(state, request, result, require_root=require_root)
    return {"request_id": request["request_id"], "result": result,
            "broker_receipt": receipt}
