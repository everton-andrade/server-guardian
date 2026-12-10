"""Adversarial tests for offline commercial renewal and revocation."""

from __future__ import annotations

import base64
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from modules.module_08.contracts.canonical import parse_document, signing_bytes as license_bytes
from modules.module_08.renewal import (DocumentStatus, import_renewal, import_revocations,
                                       read_revocation_snapshot, verify_renewal,
                                       verify_revocations)
from modules.module_08.renewal.contracts import (SignedRenewal, SignedRevocations,
                                                 signing_bytes)
from modules.module_08.revocation import RevocationStatus, check_revocation


def _json(value: dict[str, Any]) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode("ascii")


def _sign(value: dict[str, Any], key: Ed25519PrivateKey, kind: str) -> bytes:
    if kind == "license":
        bytes_to_sign = license_bytes(parse_document(_json(value)))
    else:
        model = SignedRenewal if kind == "renewal" else SignedRevocations
        bytes_to_sign = signing_bytes(model.model_validate(value))
    value["signature"] = base64.urlsafe_b64encode(key.sign(bytes_to_sign)).rstrip(b"=").decode()
    return _json(value)


@pytest.fixture
def issuer() -> tuple[Ed25519PrivateKey, dict[str, bytes]]:
    key = Ed25519PrivateKey.generate()
    pub = key.public_key().public_bytes(
        encoding=serialization.Encoding.Raw, format=serialization.PublicFormat.Raw,
    )
    return key, {"issuer-test": pub}


def _license(key: Ed25519PrivateKey, *, expires: str = "2027-01-01T00:00:00Z",
             seats: int = 1, features: list[str] | None = None) -> bytes:
    payload = {
        "license_id": "license-test-00001", "product": "server-guardian",
        "edition": "professional", "issued_at": "2026-01-01T00:00:00Z",
        "not_before": "2026-01-01T00:00:00Z", "expires_at": expires,
        "max_servers": seats, "features": features or ["hardening"],
        "issuer_key_id": "issuer-test",
    }
    return _sign({"schema_version": 1, "payload": payload,
                  "signature": "A" * 86}, key, "license")


def _renewal(key: Ed25519PrivateKey, old: bytes, new: bytes,
             revision: int = 1) -> bytes:
    return _sign({"schema_version": 1, "payload": {
        "license_id": "license-test-00001", "revision": revision,
        "previous_sha256": hashlib.sha256(old).hexdigest(),
        "replacement_sha256": hashlib.sha256(new).hexdigest(),
        "issued_at": "2026-06-01T00:00:00Z", "issuer_key_id": "issuer-test",
    }, "signature": "A" * 86}, key, "renewal")


def _list(key: Ed25519PrivateKey, *, seq: int = 1,
          license_ids: list[str] | None = None,
          activation_ids: list[str] | None = None,
          key_ids: list[str] | None = None,
          expires: str = "2027-12-01T00:00:00Z") -> bytes:
    return _sign({"schema_version": 1, "payload": {
        "sequence": seq, "issued_at": "2026-01-01T00:00:00Z",
        "expires_at": expires, "issuer_key_id": "issuer-test",
        "license_ids": license_ids or [], "activation_ids": activation_ids or [],
        "issuer_key_ids": key_ids or [],
    }, "signature": "A" * 86}, key, "revocation")


def _check(document: bytes | None, keys: dict[str, bytes],
           **updates: Any) -> RevocationStatus:
    kwargs: dict[str, Any] = {
        "license_id": "license-test-00001", "activation_id": "act-" + "a" * 32,
        "license_issuer_key_id": "issuer-test", "activation_issuer_key_id": "issuer-test",
        "now": datetime(2026, 6, 1, tzinfo=timezone.utc),
    }
    kwargs.update(updates)
    return check_revocation(document, keys, **kwargs).status


def test_valid_renewal_and_transfer_of_entitlements(issuer: Any) -> None:
    key, keys = issuer
    old = _license(key)
    new = _license(key, seats=5, expires="2028-01-01T00:00:00Z",
                   features=["audit", "hardening"])
    result = verify_renewal(_renewal(key, old, new), old, new, keys)
    assert result.authenticated
    assert result.document is not None


@pytest.mark.parametrize("component", ["old", "new", "renewal"])
def test_tampered_renewal_chain_rejected(issuer: Any, component: str) -> None:
    key, keys = issuer
    old = _license(key)
    new = _license(key, seats=6)
    renewal = _renewal(key, old, new)
    parts = {"old": old, "new": new, "renewal": renewal}
    parts[component] = parts[component].replace(b"issuer-test", b"issuer-fake")
    assert not verify_renewal(parts["renewal"], parts["old"], parts["new"], keys).authenticated


def test_validly_signed_but_wrong_chain_rejected(issuer: Any) -> None:
    key, keys = issuer
    old = _license(key)
    new = _license(key, seats=6)
    third = _license(key, seats=7)
    assert verify_renewal(_renewal(key, old, new), old, third, keys).status is DocumentStatus.INVALID_CHAIN


def test_renewal_cannot_shorten_expiration(issuer: Any) -> None:
    key, keys = issuer
    old = _license(key, expires="2029-01-01T00:00:00Z")
    new = _license(key, expires="2028-01-01T00:00:00Z")
    assert verify_renewal(_renewal(key, old, new), old, new, keys).status is DocumentStatus.INVALID_CHAIN


def test_renewal_state_idempotent_and_no_rollback(issuer: Any, tmp_path: Path) -> None:
    key, keys = issuer
    old = _license(key)
    new = _license(key, seats=2)
    next_license = _license(key, seats=3)
    path = tmp_path / "state.db"
    first = _renewal(key, old, new)
    second = _renewal(key, new, next_license, revision=2)
    assert import_renewal(path, first, old, new, keys)
    assert import_renewal(path, first, old, new, keys)
    assert import_renewal(path, second, new, next_license, keys)
    assert not import_renewal(path, first, old, new, keys)
    assert not import_renewal(path, _renewal(key, old, next_license, revision=3),
                              old, next_license, keys)


def test_renewal_requires_first_revision(issuer: Any, tmp_path: Path) -> None:
    key, keys = issuer
    old, new = _license(key), _license(key, seats=2)
    assert not import_renewal(tmp_path / "db", _renewal(key, old, new, revision=3),
                              old, new, keys)


def test_signed_revocation_and_clear(issuer: Any) -> None:
    key, keys = issuer
    document = _list(key)
    assert verify_revocations(document, keys).authenticated
    assert _check(document, keys) is RevocationStatus.CLEAR


@pytest.mark.parametrize("field,values", [
    ("license_ids", ["license-test-00001"]),
    ("activation_ids", ["act-" + "a" * 32]),
    ("issuer_key_ids", ["issuer-test"]),
])
def test_revoked_entities(issuer: Any, field: str, values: list[str]) -> None:
    key, keys = issuer
    assert _check(_list(key, **{field.replace("issuer_key_ids", "key_ids"): values}), keys) is RevocationStatus.REVOKED


def test_revocation_unknown_and_expired(issuer: Any) -> None:
    key, keys = issuer
    assert _check(None, keys) is RevocationStatus.UNKNOWN
    assert _check(_list(key, expires="2026-03-01T00:00:00Z"), keys) is RevocationStatus.UNKNOWN


def test_revocation_stale_still_reports_known_revocation(issuer: Any) -> None:
    key, keys = issuer
    assert _check(_list(key, license_ids=["license-test-00001"],
                        expires="2026-03-01T00:00:00Z"), keys) is RevocationStatus.REVOKED


def test_revocation_state_monotonic(issuer: Any, tmp_path: Path) -> None:
    key, keys = issuer
    path = tmp_path / "revocations.db"
    first = _list(key, seq=1)
    second = _list(key, seq=2, license_ids=["license-test-00001"])
    assert import_revocations(path, first, keys)
    assert import_revocations(path, first, keys)
    assert import_revocations(path, second, keys)
    assert not import_revocations(path, first, keys)
    assert read_revocation_snapshot(path, keys) == second
    assert _check(read_revocation_snapshot(path, keys), keys) is RevocationStatus.REVOKED


def test_same_sequence_conflicting_document_rejected(issuer: Any, tmp_path: Path) -> None:
    key, keys = issuer
    path = tmp_path / "revocations.db"
    assert import_revocations(path, _list(key), keys)
    assert not import_revocations(path, _list(key, license_ids=["license-test-00001"]), keys)


def test_revocation_signature_tampering(issuer: Any) -> None:
    key, keys = issuer
    doc = _list(key)
    obj = json.loads(doc)
    obj["payload"]["license_ids"] = ["license-test-00001"]
    assert verify_revocations(_json(obj), keys).status is DocumentStatus.INVALID_SIGNATURE
    assert _check(_json(obj), keys) is RevocationStatus.INVALID_LIST


def test_reject_unknown_issuer(issuer: Any) -> None:
    key, _ = issuer
    assert verify_revocations(_list(key), {}).status is DocumentStatus.UNKNOWN_ISSUER


@pytest.mark.parametrize("bad", [b"{", b"\xff", b"x" * 65537,
                                      b'{"schema_version":1,"schema_version":1}',
                                      b'{"schema_version":1.0}'])
def test_reject_malformed(bad: bytes, issuer: Any) -> None:
    _, keys = issuer
    assert verify_revocations(bad, keys).status is DocumentStatus.INVALID_FORMAT


def test_refuse_unsafe_state(issuer: Any, tmp_path: Path) -> None:
    key, keys = issuer
    path = tmp_path / "state.db"
    path.symlink_to(tmp_path / "elsewhere")
    assert not import_revocations(path, _list(key), keys)


def test_revocation_no_network(issuer: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    import socket

    def deny(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("network must not be used")

    monkeypatch.setattr(socket.socket, "connect", deny)
    key, keys = issuer
    assert _check(_list(key), keys) is RevocationStatus.CLEAR
