"""Root-broker Lynis operations: signed request, allowlisted execution.

Installation remains fail-closed until official package provenance is proven.
Audit artifacts remain server-local until signed transport is implemented.
"""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from p2_privileged_broker import STATE
from p2_signed_policy import Denied
from sg00_lynis_signed_policy import authorize
from sg00_lynis_broker_receipts import issue as sign_broker_result
from sg00_lynis_inspection import inspect_lynis
from sg00_lynis_backend import audit, ROOT as ARTIFACT_ROOT
from sg00_lynis_artifact_chunks import manifest as artifact_manifest, read_chunk
from sg00_lynis_apt_install import install_lynis, InstallRejected
from sg00_lynis_queue import enqueue_operation, QueueFailure


AuditFn = Callable[[str], dict[str, object]]
InspectFn = Callable[[], dict[str, object]]


def evaluate_lynis(
    body: bytes,
    *,
    root: Path = STATE,
    require_root: bool = True,
    inspect_fn: InspectFn = inspect_lynis,
    audit_fn: AuditFn = audit,
) -> dict[str, Any]:
    """Execute only the authorized Lynis operation inside existing broker.

    Root context and Unix peer validation are required from socket bridge.
    The shared signed policy spends nonce before any permitted invocation.
    """
    if require_root and root != STATE:
        raise Denied('Unexpected broker root')
    request = authorize(body, root, require_root=require_root)
    operation = request['operation']
    if operation in {'package.install.lynis', 'audit.lynis.run'}:
        if not require_root:
            raise Denied('Privileged executor unavailable')
        try:
            result = enqueue_operation(request, root=root)
        except QueueFailure as exc:
            result = {'schema': ('sg00.lynis-install.v1' if operation == 'package.install.lynis'
                                 else 'sg00.lynis-local-audit.v1'), 'status': 'failed',
                      'changed': 'unknown', 'error': str(exc)[:180]}
    elif operation == 'audit.lynis.inspect':
        result = inspect_fn()
    elif operation == 'audit.lynis.artifact.manifest':
        result = artifact_manifest(ARTIFACT_ROOT, request['execution_id'], request['artifact_name'])
    elif operation == 'audit.lynis.artifact.chunk':
        result = read_chunk(ARTIFACT_ROOT, request['execution_id'], request['artifact_name'], request['chunk_index'], request['expected_sha256'], request['expected_size'])
    else:
        raise Denied('Operation not supported')
    if not isinstance(result, dict):
        raise Denied('Invalid operation result')
    broker_receipt = sign_broker_result(root, request, result) if require_root else None
    now = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
    return {
        'schema': 'sg00.lynis-broker-result.v1',
        'request_id': request['request_id'],
        'controller_id': request['controller_id'],
        'server_id': request['server_id'],
        'execution_id': request['execution_id'],
        'operation': operation,
        'completed_at': now,
        'result': result,
        **({'broker_receipt': broker_receipt} if broker_receipt is not None else {}),
        'broker_receipt_verified': False,
        'artifact_transport_verified': False,
    }
