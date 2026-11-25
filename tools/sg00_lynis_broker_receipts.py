"""Root-broker signed receipts for allowlisted Lynis results.

Uses the already provisioned P2 broker signing key, with an independent
cryptographic domain. This cannot sign caller-provided arbitrary documents:
only the M00 broker calls issue() after verifying an M00 signed request.
"""
from __future__ import annotations

import base64
import hashlib
from pathlib import Path
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey, Ed25519PublicKey,
)

from p2_execution_receipts import _read_safe_file
from p2_signed_policy import canonical

DOMAIN = b'server-guardian/lynis/broker-receipt/v1\0'
KEY = 'p2-receipt-signing.key'
SCHEMA = 'sg00.lynis-broker-receipt.v1'
FIELDS = frozenset({
    'schema', 'request_id', 'execution_id', 'controller_id', 'server_id',
    'operation', 'result_sha256', 'signature',
})


def issue(root: Path, request: dict[str, Any], result: dict[str, Any]) -> dict[str, str]:
    """Sign only the trusted broker's computed result, not a caller document."""
    if not isinstance(result, dict):
        raise ValueError('Invalid broker result')
    from os import geteuid
    if geteuid() != 0:
        raise ValueError('Root broker required')
    import p2_privileged_broker
    if root != p2_privileged_broker.STATE:
        raise ValueError('Nonstandard broker state')
    secret = _read_safe_file(root / KEY, owner=0)
    if len(secret) != 32:
        raise ValueError('Invalid broker receipt key')
    unsigned = {
        'schema': SCHEMA, 'request_id': request['request_id'],
        'execution_id': request['execution_id'],
        'controller_id': request['controller_id'],
        'server_id': request['server_id'],
        'operation': request['operation'],
        'result_sha256': hashlib.sha256(canonical(result)).hexdigest(),
    }
    signature = Ed25519PrivateKey.from_private_bytes(secret).sign(
        DOMAIN + canonical(unsigned)
    )
    return {**unsigned, 'signature': base64.b64encode(signature).decode('ascii')}


def verify(receipt: Any, request: dict[str, Any], result: dict[str, Any],
           pinned_broker: dict[str, str]) -> bool:
    """Verify every request/result binding against a pinned public broker key."""
    if not isinstance(receipt, dict) or set(receipt) != FIELDS:
        return False
    try:
        if receipt['schema'] != SCHEMA:
            return False
        for key in ('request_id', 'execution_id', 'controller_id',
                    'server_id', 'operation'):
            if receipt[key] != request[key]:
                return False
        if receipt['result_sha256'] != hashlib.sha256(canonical(result)).hexdigest():
            return False
        if pinned_broker.get('schema') != 'sg00.p2-receipt-public.v1':
            return False
        public_bytes = base64.b64decode(pinned_broker['public_key'], validate=True)
        signature = base64.b64decode(receipt['signature'], validate=True)
        if len(public_bytes) != 32 or len(signature) != 64:
            return False
        unsigned = {key: value for key, value in receipt.items() if key != 'signature'}
        Ed25519PublicKey.from_public_bytes(public_bytes).verify(
            signature, DOMAIN + canonical(unsigned)
        )
        return True
    except (ValueError, TypeError, KeyError, InvalidSignature):
        return False
