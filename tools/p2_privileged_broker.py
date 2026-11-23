"""Root-only P2 laboratory broker; never accepts arbitrary paths or commands.

Not wired into Controller/Agent signed protocol. No production changes.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import stat
import sys
from uuid import UUID

from transaction_lab import LabTransactions, digest

STATE = Path('/var/lib/server-guardian/p2-broker-lab')
PAYLOADS = {
    'lab_alpha': b'broker=alpha\n',
    'lab_beta': b'broker=beta\n',
}
ACTIONS = frozenset({'initialize', 'prepare', 'apply', 'recover', 'status', 'unresolved'})


def ensure_root_state(root: Path, *, require_root: bool = True) -> None:
    """Reject caller-supplied paths in production and untrusted state trees."""
    if require_root and os.geteuid() != 0:
        raise PermissionError('Root required')
    if root.is_symlink():
        raise ValueError('State directory symlink')
    if root.exists():
        info = root.lstat()
        if not stat.S_ISDIR(info.st_mode):
            raise ValueError('State root is not a directory')
        if require_root and (info.st_uid != 0 or stat.S_IMODE(info.st_mode) != 0o700):
            raise PermissionError('Unsafe state ownership or mode')
    elif require_root:
        raise FileNotFoundError('State root must be prepared by installer')


def execute(
    action: str,
    *,
    txid: str | None = None,
    payload: str | None = None,
    interrupt: bool = False,
    root: Path = STATE,
    require_root: bool = True,
) -> dict[str, object]:
    """Strictly enumerated operations against one hardcoded lab fixture."""
    if action not in ACTIONS:
        raise ValueError('Unsupported operation')
    if require_root and root != STATE:
        raise ValueError('Custom state path forbidden')
    if (payload is not None) != (action in {'prepare', 'apply'}):
        raise ValueError('Invalid payload presence')
    if payload is not None and payload not in PAYLOADS:
        raise ValueError('Payload not allowlisted')
    if (txid is not None) != (action in {'apply', 'status'}):
        raise ValueError('Invalid transaction identifier presence')
    if txid is not None:
        txid = str(UUID(txid))
    if interrupt and action != 'apply':
        raise ValueError('Interrupt restricted to apply')
    ensure_root_state(root, require_root=require_root)
    manager = LabTransactions(root)
    if action == 'initialize':
        manager.initialize_fixture()
        return {'action': action, 'status': 'initialized',
                'fixture_sha256': digest(manager.target.read_bytes())}
    if action == 'prepare':
        assert payload is not None
        created = manager.prepare(PAYLOADS[payload])
        return {'action': action, 'txid': created, 'status': manager.status(created)}
    if action == 'apply':
        assert txid is not None and payload is not None
        manager.apply(txid, PAYLOADS[payload], interrupt_after_write=interrupt)
        return {'action': action, 'txid': txid, 'status': manager.status(txid)}
    if action == 'recover':
        return {'action': action, 'recovery': manager.recover(),
                'unresolved': manager.unresolved()}
    if action == 'status':
        assert txid is not None
        return {'action': action, 'txid': txid, 'status': manager.status(txid)}
    return {'action': action, 'unresolved': manager.unresolved()}


def main() -> int:
    parser = argparse.ArgumentParser(description='Root-only restricted lab broker')
    parser.add_argument('action', choices=sorted(ACTIONS))
    parser.add_argument('--txid')
    parser.add_argument('--payload', choices=sorted(PAYLOADS))
    parser.add_argument('--interrupt', action='store_true')
    args = parser.parse_args()
    os.umask(0o077)
    try:
        result = execute(args.action, txid=args.txid, payload=args.payload,
                         interrupt=args.interrupt)
    except (PermissionError, ValueError, OSError) as exc:
        print(f'ERROR: broker rejected request ({type(exc).__name__})', file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
