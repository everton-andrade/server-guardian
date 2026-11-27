"""Root-broker signature binding tests: no network, sudo or package actions."""
from __future__ import annotations

import base64
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from sg00_lynis_broker_receipts import issue, verify


def test_signed_receipt_binds_request_and_result(tmp_path: Path) -> None:
    private = Ed25519PrivateKey.generate()
    raw = private.private_bytes(serialization.Encoding.Raw,
                                serialization.PrivateFormat.Raw,
                                serialization.NoEncryption())
    public = private.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    trusted = {'schema': 'sg00.p2-receipt-public.v1',
               'public_key': base64.b64encode(public).decode('ascii')}
    request = {key: str(uuid4()) for key in
               ('request_id', 'execution_id', 'controller_id', 'server_id')}
    request['operation'] = 'audit.lynis.run'
    result = {'status': 'collected', 'hardening_index': 60}
    with (patch('os.geteuid', return_value=0),
          patch('p2_privileged_broker.STATE', tmp_path),
          patch('sg00_lynis_broker_receipts._read_safe_file', return_value=raw)):
        receipt = issue(tmp_path, request, result)
    assert verify(receipt, request, result, trusted)
    assert not verify(receipt, request, {'hardening_index': 99}, trusted)
    assert not verify(receipt, {**request, 'server_id': str(uuid4())}, result, trusted)
    assert not verify({**receipt, 'signature': 'invalid'}, request, result, trusted)
    assert not verify(receipt, request, result, {'schema': 'wrong', 'public_key': trusted['public_key']})
