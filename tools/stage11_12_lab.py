"""Acceptance probe for stages 11 and 12; host fixture only, no VM writes."""
from __future__ import annotations

import json
from pathlib import Path
import tempfile

from transaction_lab import LabTransactions, atomic_replace


def main() -> int:
    with tempfile.TemporaryDirectory(prefix='sg00-tx-', dir=None) as folder:
        manager = LabTransactions(Path(folder))
        manager.initialize_fixture()
        initial = manager.target.read_bytes()
        transaction = manager.prepare(b'baseline=temporary-change\n')
        assert manager.target.read_bytes() == initial
        print('PASS: prepare writes durable backup without changing the fixture')
        manager.apply(transaction, b'baseline=temporary-change\n', interrupt_after_write=True)
        assert manager.status(transaction) == 'applying'
        after_restart = LabTransactions(Path(folder))
        recovered = after_restart.recover()
        assert recovered == [{'id': transaction, 'status': 'rolled_back'}]
        assert after_restart.target.read_bytes() == initial
        print('PASS: interrupted transaction rolled back after coordinator restart')
        next_id = after_restart.prepare(b'baseline=another-change\n')
        after_restart.apply(next_id, b'baseline=another-change\n')
        assert after_restart.status(next_id) == 'success'
        print('PASS: verified application recorded durable success')
        drift_id = after_restart.prepare(b'baseline=drift-test\n')
        after_restart.apply(drift_id, b'baseline=drift-test\n', interrupt_after_write=True)
        atomic_replace(after_restart.target, b'external-change\n', 0o600)
        assert after_restart.recover() == [{'id': drift_id, 'status': 'pending_reconciliation'}]
        assert after_restart.target.read_bytes() == b'external-change\n'
        print('PASS: third-party modification preserved; pending reconciliation')
        print(json.dumps({'transactions': [transaction, next_id, drift_id],
                          'unresolved': after_restart.unresolved()}, indent=2))
    print('PASS: stages 11/12 fixture-only; no VM, sudo or hardening changes')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
