"""P2 lab fixture executor: one fixed unprivileged target, no shell or sudo.

Runs on the Ubuntu VM as sgagent. NOT a production privileged executor.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
from uuid import UUID

from transaction_lab import LabTransactions, digest

STATE = Path('/var/lib/server-guardian/agent-p2-fixtures')
PAYLOADS = {
    'demo_a': b'baseline=demo-a\n',
    'demo_b': b'baseline=demo-b\n',
}


def execute(action: str, *, txid: str | None = None,
            payload: str | None = None, interrupt: bool = False,
            root: Path = STATE) -> dict[str, object]:
    """Execute strictly enumerated fixture operations; reject unknown inputs."""
    if action not in {'initialize', 'prepare', 'apply', 'recover', 'status', 'unresolved'}:
        raise ValueError('Unsupported action')
    if action in {'prepare', 'apply'} and payload not in PAYLOADS:
        raise ValueError('Unsupported payload')
    if action in {'apply', 'status'}:
        if txid is None:
            raise ValueError('Transaction ID required')
        txid = str(UUID(txid))
    elif txid is not None:
        raise ValueError('Unexpected transaction ID')
    if payload is not None and action not in {'prepare', 'apply'}:
        raise ValueError('Unexpected payload')
    if interrupt and action != 'apply':
        raise ValueError('Interrupt only permitted for apply fixture')
    # No arbitrary path input in the CLI. The optional root is for unit tests.
    manager = LabTransactions(root)
    if action == 'initialize':
        manager.initialize_fixture()
    elif action == 'prepare':
        txid = manager.prepare(PAYLOADS[payload])
    elif action == 'apply':
        manager.apply(txid, PAYLOADS[payload], interrupt_after_write=interrupt)
    elif action == 'recover':
        recovery = manager.recover()
        return {'action': action, 'recovery': recovery, 'unresolved': manager.unresolved()}
    elif action == 'status':
        return {'action': action, 'txid': txid, 'status': manager.status(txid)}
    elif action == 'unresolved':
        return {'action': action, 'unresolved': manager.unresolved()}
    return {
        'action': action,
        'txid': txid,
        'status': manager.status(txid) if txid else 'initialized',
        'fixture_sha256': digest(manager.target.read_bytes()),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description='P2 unprivileged fixture-only executor')
    parser.add_argument('action', choices=('initialize', 'prepare', 'apply',
                                           'recover', 'status', 'unresolved'))
    parser.add_argument('--txid')
    parser.add_argument('--payload', choices=tuple(PAYLOADS))
    parser.add_argument('--interrupt', action='store_true')
    args = parser.parse_args()
    os.umask(0o077)
    if os.geteuid() == 0:
        print('ERROR: refuses root execution', file=sys.stderr)
        return 2
    try:
        result = execute(args.action, txid=args.txid,
                         payload=args.payload, interrupt=args.interrupt)
    except (ValueError, OSError) as exc:
        print(f'ERROR: P2 fixture operation rejected: {type(exc).__name__}', file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
