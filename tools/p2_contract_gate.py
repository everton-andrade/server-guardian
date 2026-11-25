"""Read-only wire-format gate for legacy audit and P2 fixture envelopes.

This is NOT an authorization decision and MUST NOT invoke the broker.
Original Agent/broker signature, permissions and replay checks remain mandatory.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
from typing import Any

MAX_BYTES = 4096
P2_FIELDS = frozenset({
    'schema', 'request_id', 'controller_id', 'server_id', 'action',
    'payload', 'txid', 'issued_at', 'expires_at', 'nonce', 'signature',
})
P2_ACTIONS = frozenset({'prepare', 'apply', 'recover', 'status', 'unresolved'})
AUDIT_ACTIONS = frozenset({'audit'})


class ContractRejected(ValueError):
    """Unrecognized, ambiguous, or unsafe envelope structure."""


@dataclass(frozen=True)
class OperationDescriptor:
    protocol: str
    action: str
    controller_id: str
    server_id: str
    request_id: str
    privileged: bool


def _unique_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ContractRejected('Duplicate JSON member')
        result[key] = value
    return result


def _invalid_constant(_value: str) -> None:
    raise ContractRejected('Invalid JSON numeric constant')


def _text(value: Any) -> str:
    if not isinstance(value, str) or not value or len(value) > 256:
        raise ContractRejected('Missing or invalid identifier')
    return value


def describe(body: bytes) -> OperationDescriptor:
    """Classify only. Does not verify a signature or grant permission."""
    if not isinstance(body, bytes) or not body or len(body) > MAX_BYTES:
        raise ContractRejected('Invalid envelope size')
    try:
        document = json.loads(
            body.decode('utf-8'), object_pairs_hook=_unique_pairs,
            parse_constant=_invalid_constant,
        )
    except (UnicodeError, ValueError) as exc:
        raise ContractRejected('Invalid envelope JSON') from exc
    if not isinstance(document, dict):
        raise ContractRejected('Envelope must be an object')
    if 'schema' in document and 'protocol_version' in document:
        raise ContractRejected('Mixed protocol schemas')
    if 'schema' in document:
        if set(document) != P2_FIELDS or type(document['schema']) is not int or document['schema'] != 1:
            raise ContractRejected('Invalid P2 schema')
        action = document['action']
        if not isinstance(action, str) or action not in P2_ACTIONS:
            raise ContractRejected('Unsupported P2 action')
        if not isinstance(document['signature'], str) or not document['signature']:
            raise ContractRejected('Missing P2 signature')
        return OperationDescriptor(
            protocol='p2-fixture-v1', action=action,
            controller_id=_text(document['controller_id']),
            server_id=_text(document['server_id']),
            request_id=_text(document['request_id']), privileged=True,
        )
    if document.get('protocol_version') != '1.0':
        raise ContractRejected('Unsupported audit protocol')
    if document.get('operation') not in AUDIT_ACTIONS:
        raise ContractRejected('Only audit is permitted in the legacy protocol')
    if 'signature' not in document or not isinstance(document['signature'], str) or not document['signature']:
        raise ContractRejected('Missing audit signature')
    return OperationDescriptor(
        protocol='audit-v1', action='audit',
        controller_id=_text(document.get('controller_id')),
        server_id=_text(document.get('server_id')),
        request_id=_text(document.get('request_id')), privileged=False,
    )
