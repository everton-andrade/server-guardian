"""Stages 11/12: isolated fixture-only transaction and crash-recovery checks."""
from __future__ import annotations

from pathlib import Path
import sqlite3
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools'))
from transaction_lab import LabTransactions, atomic_replace  # noqa: E402


def setup(tmp_path: Path) -> LabTransactions:
    manager = LabTransactions(tmp_path / 'isolated')
    manager.initialize_fixture()
    return manager


def test_prepare_no_change(tmp_path: Path) -> None:
    m = setup(tmp_path)
    old = m.target.read_bytes()
    txid = m.prepare(b'baseline=updated\n')
    assert m.status(txid) == 'prepared'
    assert m.target.read_bytes() == old
    assert (m.backup_dir / f'{txid}.bak').read_bytes() == old


def test_apply_verifies_success(tmp_path: Path) -> None:
    m = setup(tmp_path)
    txid = m.prepare(b'baseline=updated\n')
    m.apply(txid, b'baseline=updated\n')
    assert m.status(txid) == 'success'
    assert m.target.read_bytes() == b'baseline=updated\n'
    assert not m.unresolved()


def test_failed_postcondition_is_persisted(tmp_path: Path, monkeypatch) -> None:
    manager = setup(tmp_path)
    payload = b'baseline=updated\n'
    transaction = manager.prepare(payload)
    reads = iter((manager.target.read_bytes(), b'unexpected readback\n'))
    monkeypatch.setattr(manager, '_read', lambda: next(reads))

    with pytest.raises(ValueError, match='Postcondition failed'):
        manager.apply(transaction, payload)

    restarted = LabTransactions(manager.root)
    assert restarted.status(transaction) == 'pending_reconciliation'
    with sqlite3.connect(restarted.database) as database:
        event = database.execute(
            'SELECT status FROM events WHERE transaction_id=? ORDER BY rowid DESC LIMIT 1',
            (transaction,),
        ).fetchone()
    assert event == ('pending_reconciliation',)
    assert restarted.recover() == [{
        'id': transaction, 'status': 'pending_reconciliation',
    }]


def test_direct_rollback_persists_drift(tmp_path: Path) -> None:
    manager = setup(tmp_path)
    payload = b'baseline=updated\n'
    transaction = manager.prepare(payload)
    manager.apply(transaction, payload, interrupt_after_write=True)
    atomic_replace(manager.target, b'external\n', 0o600)

    with pytest.raises(ValueError, match='Target drift'):
        manager.rollback(transaction)

    assert LabTransactions(manager.root).status(transaction) == 'pending_reconciliation'
    assert manager.target.read_bytes() == b'external\n'


def test_mismatched_payload_refused(tmp_path: Path) -> None:
    m = setup(tmp_path)
    txid = m.prepare(b'baseline=updated\n')
    with pytest.raises(ValueError):
        m.apply(txid, b'wrong\n')
    assert m.status(txid) == 'prepared'
    assert m.target.read_bytes() == b'baseline=secure\n'


def test_transaction_blocks_concurrent_change(tmp_path: Path) -> None:
    m = setup(tmp_path)
    txid = m.prepare(b'one\n')
    with pytest.raises(ValueError):
        m.prepare(b'two\n')
    m.rollback(txid)
    new = m.prepare(b'two\n')
    assert new != txid


def test_recover_prepared_without_write(tmp_path: Path) -> None:
    m = setup(tmp_path)
    txid = m.prepare(b'one\n')
    restarted = LabTransactions(m.root)
    assert restarted.recover() == [{'id': txid, 'status': 'rolled_back'}]
    assert restarted.target.read_bytes() == b'baseline=secure\n'


def test_recover_interrupted_after_durable_write(tmp_path: Path) -> None:
    m = setup(tmp_path)
    txid = m.prepare(b'baseline=updated\n')
    m.apply(txid, b'baseline=updated\n', interrupt_after_write=True)
    assert m.status(txid) == 'applying'
    restarted = LabTransactions(m.root)
    assert restarted.recover() == [{'id': txid, 'status': 'rolled_back'}]
    assert restarted.target.read_bytes() == b'baseline=secure\n'
    assert not restarted.unresolved()


def test_manual_target_drift_fail_closed(tmp_path: Path) -> None:
    m = setup(tmp_path)
    txid = m.prepare(b'baseline=updated\n')
    m.apply(txid, b'baseline=updated\n', interrupt_after_write=True)
    atomic_replace(m.target, b'externally-changed\n', 0o600)
    assert m.recover() == [{'id': txid, 'status': 'pending_reconciliation'}]
    assert m.status(txid) == 'pending_reconciliation'
    assert m.target.read_bytes() == b'externally-changed\n'


def test_tampered_backup_never_restored(tmp_path: Path) -> None:
    m = setup(tmp_path)
    txid = m.prepare(b'baseline=updated\n')
    m.apply(txid, b'baseline=updated\n', interrupt_after_write=True)
    (m.backup_dir / f'{txid}.bak').write_bytes(b'bad backup\n')
    assert m.recover() == [{'id': txid, 'status': 'pending_reconciliation'}]
    assert m.target.read_bytes() == b'baseline=updated\n'


def test_symlink_target_refused(tmp_path: Path) -> None:
    m = setup(tmp_path)
    m.target.unlink()
    outside = tmp_path / 'outside'
    outside.write_bytes(b'do not change\n')
    m.target.symlink_to(outside)
    with pytest.raises(OSError):
        m.prepare(b'changed\n')
    assert outside.read_bytes() == b'do not change\n'


def test_no_system_path_configuration(tmp_path: Path) -> None:
    m = setup(tmp_path)
    assert m.target == m.root / 'fixtures' / 'control.txt'
    assert not hasattr(m, 'apply_system_configuration')


def test_success_cannot_rollback_reopen(tmp_path: Path) -> None:
    m = setup(tmp_path)
    txid = m.prepare(b'one\n')
    m.apply(txid, b'one\n')
    with pytest.raises(ValueError):
        m.rollback(txid)


def test_recovery_idempotent(tmp_path: Path) -> None:
    m = setup(tmp_path)
    txid = m.prepare(b'one\n')
    m.apply(txid, b'one\n', interrupt_after_write=True)
    assert len(m.recover()) == 1
    assert m.recover() == []


def test_rollback_preserves_mode(tmp_path: Path) -> None:
    m = setup(tmp_path)
    m.target.chmod(0o640)
    txid = m.prepare(b'one\n')
    m.apply(txid, b'one\n', interrupt_after_write=True)
    m.recover()
    assert (m.target.stat().st_mode & 0o777) == 0o640
