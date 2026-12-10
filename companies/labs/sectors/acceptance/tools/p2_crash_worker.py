"""Root-only P2 fault-injection worker for the fixed, disposable VM fixture.

Simulates an abrupt broker process death using os._exit without altering
system configuration. Never run against non-laboratory targets.
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import sys

from transaction_lab import LabTransactions, atomic_replace
import transaction_lab

LAB_ROOT = Path('/var/lib/server-guardian/p2-broker-lab')
PAYLOAD = b'broker=alpha\n'
EXIT_CODE = 91


def crash_worker(root: Path, txid: str, point: str) -> None:
    if point not in ('before_replace', 'after_replace'):
        raise ValueError('Unknown crash point')
    original = transaction_lab.atomic_replace

    def injecting_replace(path: Path, content: bytes, mode: int) -> None:
        if point == 'before_replace':
            os._exit(EXIT_CODE)
        original(path, content, mode)
        os._exit(EXIT_CODE)

    transaction_lab.atomic_replace = injecting_replace
    LabTransactions(root).apply(txid, PAYLOAD)
    raise AssertionError('Crash injection did not execute')


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('--txid', required=True)
    parser.add_argument('--point', required=True,
                        choices=['before_replace', 'after_replace'])
    args = parser.parse_args()
    if os.geteuid() != 0 or not LAB_ROOT.is_dir() or LAB_ROOT.is_symlink():
        print('Refusing non-root or missing lab root', file=sys.stderr)
        return 2
    crash_worker(LAB_ROOT, args.txid, args.point)
    return 1


if __name__ == '__main__':
    raise SystemExit(main())
