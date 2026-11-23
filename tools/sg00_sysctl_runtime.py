"""Signed, read-only sysctl operation in the existing root broker."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from p2_privileged_broker import STATE
from p2_signed_policy import Denied
from sg00_lynis_broker_receipts import issue as signed_receipt
from sg00_sysctl_policy import authorize
from sg00_sysctl_read import read_parameter


def evaluate_sysctl(
    body: bytes, *, root: Path = STATE, require_root: bool = True,
    read_fn: Callable[[str], dict[str, object]] = read_parameter,
    sign_fn: Callable[..., dict[str, str]] = signed_receipt,
) -> dict[str, Any]:
    if require_root and root != STATE:
        raise Denied('Alternate broker state')
    request = authorize(body, root, require_root=require_root)
    value = read_fn(request['parameter'])
    if (type(value) is not dict
            or value.get('schema') != 'sg00.sysctl-read-value.v1'
            or value.get('parameter') != request['parameter']
            or type(value.get('value')) is not int
            or value['value'] not in (0, 1)
            or value.get('changed') is not False
            or value.get('source') != 'procfs'):
        raise Denied('Invalid read result')
    receipt = sign_fn(root, request, value) if require_root else None
    return {
        'schema': 'sg00.sysctl-broker-result.v1',
        'request_id': request['request_id'],
        'execution_id': request['execution_id'],
        'controller_id': request['controller_id'],
        'server_id': request['server_id'],
        'operation': request['operation'],
        'parameter': request['parameter'],
        'completed_at': datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z'),
        'result': value,
        **({'broker_receipt': receipt} if receipt is not None else {}),
    }
