"""Signed Lynis intent tests; no system mutation."""
import base64
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from uuid import uuid4

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from p2_signed_policy import Denied, canonical
from sg00_lynis_signed_policy import DOMAIN, PURPOSE, authorize


def environment(tmp_path: Path):
    key = Ed25519PrivateKey.generate()
    pub = key.public_key().public_bytes(serialization.Encoding.Raw,
                                         serialization.PublicFormat.Raw)
    controller = str(uuid4())
    server = str(uuid4())
    policy = {'controller_id': controller, 'server_id': server,
              'controller_public_key': base64.b64encode(pub).decode()}
    (tmp_path / 'p2-policy.json').write_text(json.dumps(policy))
    now = datetime(2026, 11, 17, tzinfo=timezone.utc)
    doc = {
        'schema': 1, 'purpose': PURPOSE, 'request_id': str(uuid4()),
        'controller_id': controller, 'server_id': server,
        'execution_id': str(uuid4()), 'operation': 'audit.lynis.inspect',
        'approved_install': False, 'issued_at': (now - timedelta(seconds=3)).isoformat().replace('+00:00', 'Z'),
        'expires_at': (now + timedelta(seconds=60)).isoformat().replace('+00:00', 'Z'),
        'nonce': 'a' * 48,
    }
    return key, now, doc


def signed(key, doc):
    raw = DOMAIN + canonical(doc)
    return json.dumps({**doc, 'signature': base64.b64encode(key.sign(raw)).decode()}).encode()


def test_valid_inspect(tmp_path):
    key, now, doc = environment(tmp_path)
    req = authorize(signed(key, doc), tmp_path, require_root=False, now=now)
    assert req['operation'] == 'audit.lynis.inspect'


def test_replay(tmp_path):
    key, now, doc = environment(tmp_path)
    body = signed(key, doc)
    authorize(body, tmp_path, require_root=False, now=now)
    with pytest.raises(Denied):
        authorize(body, tmp_path, require_root=False, now=now)


@pytest.mark.parametrize('change', ['operation', 'server_id', 'controller_id', 'execution_id',
                                    'approved_install', 'purpose', 'nonce'])
def test_tampered(tmp_path, change):
    key, now, doc = environment(tmp_path)
    original = signed(key, doc)
    altered = json.loads(original)
    altered[change] = 'corrupted'
    with pytest.raises(Denied):
        authorize(json.dumps(altered).encode(), tmp_path, require_root=False, now=now)


def test_rejected_install_without_consent(tmp_path):
    key, now, doc = environment(tmp_path)
    doc['operation'] = 'package.install.lynis'
    with pytest.raises(Denied):
        authorize(signed(key, doc), tmp_path, require_root=False, now=now)


def test_valid_install_with_consent(tmp_path):
    key, now, doc = environment(tmp_path)
    doc.update(operation='package.install.lynis', approved_install=True)
    assert authorize(signed(key, doc), tmp_path, require_root=False, now=now)['approved_install']


def test_expired(tmp_path):
    key, now, doc = environment(tmp_path)
    with pytest.raises(Denied):
        authorize(signed(key, doc), tmp_path, require_root=False,
                  now=now + timedelta(hours=1))


def test_duplicate_json_member(tmp_path):
    key, now, doc = environment(tmp_path)
    body = signed(key, doc)
    body = body.replace(b'"schema": 1,', b'"schema": 1, "schema": 1,')
    with pytest.raises(Denied):
        authorize(body, tmp_path, require_root=False, now=now)


def test_unknown_operation(tmp_path):
    key, now, doc = environment(tmp_path)
    doc['operation'] = 'shell.run'
    with pytest.raises(Denied):
        authorize(signed(key, doc), tmp_path, require_root=False, now=now)


def test_cross_protocol_signature(tmp_path):
    key, now, doc = environment(tmp_path)
    signature = key.sign(canonical(doc))  # no Lynis domain separation
    body = json.dumps({**doc, 'signature': base64.b64encode(signature).decode()}).encode()
    with pytest.raises(Denied):
        authorize(body, tmp_path, require_root=False, now=now)


def test_oversized(tmp_path):
    key, now, doc = environment(tmp_path)
    with pytest.raises(Denied):
        authorize(b' ' * 5000, tmp_path, require_root=False, now=now)
