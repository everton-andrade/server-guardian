"""Pure wire-format tests; no VM, socket or privileged operation."""
from __future__ import annotations

import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from p2_contract_gate import ContractRejected, describe  # noqa: E402
import pytest  # noqa: E402


def p2(**changes):
    request = dict(schema=1, request_id='request-1', controller_id='ctrl-1',
                   server_id='server-1', action='prepare', payload='lab_alpha',
                   txid=None, issued_at='2026-01-01T00:00:00Z',
                   expires_at='2026-01-01T00:01:00Z', nonce='x'*48, signature='signed')
    request.update(changes)
    return json.dumps(request).encode()


def audit(**changes):
    request = dict(protocol_version='1.0', request_id='request-2',
                   controller_id='ctrl-1', server_id='server-1',
                   operation='audit', signature='signed')
    request.update(changes)
    return json.dumps(request).encode()


def test_p2_is_classified_but_not_authorized():
    result = describe(p2())
    assert (result.protocol, result.action, result.privileged) == ('p2-fixture-v1', 'prepare', True)


def test_audit_is_read_only():
    result = describe(audit())
    assert (result.protocol, result.action, result.privileged) == ('audit-v1', 'audit', False)


@pytest.mark.parametrize('payload_bytes', [
    b'', b'[]', b'{', b'{"schema":1,"schema":1}',
    b'{"schema":NaN}', p2(schema=True), p2(action='sudo'),
    p2(protocol_version='1.0'), p2(signature=''),
    p2(unexpected='extra'), audit(operation='apply'), audit(protocol_version='2.0'),
    audit(signature=''), audit(schema=1), b'a'*4097,
])
def test_reject_invalid_or_ambiguous(payload_bytes):
    with pytest.raises(ContractRejected):
        describe(payload_bytes)
