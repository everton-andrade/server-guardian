"""Isolated tests for the root-only laboratory broker authorization policy."""
from __future__ import annotations

import base64
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import secrets
import sys
from uuid import uuid4

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from p2_signed_policy import Denied, authorize, canonical


@pytest.fixture
def fixture(tmp_path: Path):
    key = Ed25519PrivateKey.generate()
    controller = str(uuid4())
    server = str(uuid4())
    policy = {
        'controller_id': controller,
        'controller_public_key': base64.b64encode(key.public_key().public_bytes(
            Encoding.Raw, PublicFormat.Raw)).decode(),
        'server_id': server,
    }
    (tmp_path / 'p2-policy.json').write_text(json.dumps(policy))
    now = datetime.now(timezone.utc)
    request = {
        'schema': 1, 'request_id': str(uuid4()), 'controller_id': controller,
        'server_id': server, 'action': 'prepare', 'payload': 'lab_alpha',
        'txid': None,
        'issued_at': now.isoformat().replace('+00:00', 'Z'),
        'expires_at': (now + timedelta(seconds=90)).isoformat().replace('+00:00', 'Z'),
        'nonce': secrets.token_hex(24),
    }
    return tmp_path, key, request, now


def encode(key, request):
    data = canonical(request)
    return canonical({**request, 'signature': base64.b64encode(key.sign(data)).decode()})


def test_signed_allowed(fixture):
    root, key, request, now = fixture
    assert authorize(encode(key, request), root, require_root=False, now=now)['action'] == 'prepare'


def test_replay_rejected(fixture):
    root, key, request, now = fixture
    payload = encode(key, request)
    authorize(payload, root, require_root=False, now=now)
    with pytest.raises(Denied, match='replay'):
        authorize(payload, root, require_root=False, now=now)


@pytest.mark.parametrize('field,value', [
    ('server_id', 'bad'), ('controller_id', 'bad'), ('action', 'sudo'),
    ('payload', '/etc/passwd'), ('schema', True), ('nonce', 'x'),
    ('txid', str(uuid4())), ('issued_at', 'tomorrow'),
])
def test_invalid_data_rejected(fixture, field, value):
    root, key, request, now = fixture
    request[field] = value
    with pytest.raises(Denied):
        authorize(encode(key, request), root, require_root=False, now=now)


def test_tampering_rejected(fixture):
    root, key, request, now = fixture
    tampered = json.loads(encode(key, request))
    tampered['payload'] = 'lab_beta'
    with pytest.raises(Denied):
        authorize(canonical(tampered), root, require_root=False, now=now)


def test_expired_rejected(fixture):
    root, key, request, now = fixture
    with pytest.raises(Denied):
        authorize(encode(key, request), root, require_root=False,
                  now=now + timedelta(seconds=121))


def test_wrong_signature_rejected(fixture):
    root, key, request, now = fixture
    with pytest.raises(Denied):
        authorize(encode(Ed25519PrivateKey.generate(), request), root,
                  require_root=False, now=now)


def test_reject_extra_field(fixture):
    root, key, request, now = fixture
    request['path'] = '/etc/shadow'
    with pytest.raises(Denied):
        authorize(encode(key, request), root, require_root=False, now=now)


def test_oversize_rejected(fixture):
    root, _, _, _ = fixture
    with pytest.raises(Denied):
        authorize(b'x' * 4097, root, require_root=False)
