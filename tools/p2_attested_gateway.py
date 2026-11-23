"""Opt-in root-only P2 lab receipt gateway; no socket/SSH registration."""
from __future__ import annotations

import argparse
import json
import os
import sys

from p2_execution_receipts import (ReceiptDenied, execute_attested,
                                   initialize_key, public_identity)
from p2_privileged_broker import STATE
from p2_signed_policy import Denied, MAX_SIZE


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=('init-key', 'public', 'apply'))
    args = parser.parse_args()
    os.umask(0o077)
    try:
        if os.geteuid() != 0:
            raise ReceiptDenied('Root required')
        if args.action == 'init-key':
            result = initialize_key(STATE)
        elif args.action == 'public':
            result = public_identity(STATE)
        else:
            body = sys.stdin.buffer.read(MAX_SIZE + 1)
            result = execute_attested(body)
        print(json.dumps(result, sort_keys=True))
        return 0
    except (ReceiptDenied, Denied, ValueError, OSError, KeyError) as exc:
        print(f'SG00_P2_RECEIPT=FAIL reason={type(exc).__name__}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
