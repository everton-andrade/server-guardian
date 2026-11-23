"""Host-side acceptance: multi-target isolation and execution state machine."""
from __future__ import annotations

from pathlib import Path
import sys
from uuid import uuid4

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
import orchestrator as orch  # noqa: E402


def target(name: str) -> dict[str, str]:
    return {'name': name, 'server_id': str(uuid4()),
            'ssh_config': Path('/tmp/ssh_config'),
            'known_hosts': Path('/tmp/known_hosts'),
            'controller_state': Path('/tmp/controller'),
            'agent_public': Path('/tmp/agent_pub')}


def test_valid_transitions(tmp_path: Path) -> None:
    journal = orch.Journal(tmp_path / 'ledger.db')
    run_id = str(uuid4())
    journal.create(run_id, target('node-1'))
    journal.transition(run_id, 'node-1', 'planned', 'running')
    journal.transition(run_id, 'node-1', 'running', 'success')
    assert journal.rows(run_id)[0]['status'] == 'success'
    assert not journal.unresolved()


def test_terminal_state_cannot_reopen(tmp_path: Path) -> None:
    journal = orch.Journal(tmp_path / 'ledger.db')
    run_id = str(uuid4())
    journal.create(run_id, target('node'))
    journal.transition(run_id, 'node', 'planned', 'running')
    journal.transition(run_id, 'node', 'running', 'failed')
    with pytest.raises(ValueError):
        journal.transition(run_id, 'node', 'failed', 'running')


def test_atomic_compare_and_swap(tmp_path: Path) -> None:
    journal = orch.Journal(tmp_path / 'ledger.db')
    run_id = str(uuid4())
    journal.create(run_id, target('node'))
    journal.transition(run_id, 'node', 'planned', 'running')
    with pytest.raises(ValueError):
        journal.transition(run_id, 'node', 'planned', 'failed')


def test_persistence_across_instances(tmp_path: Path) -> None:
    path = tmp_path / 'ledger.db'
    run_id = str(uuid4())
    orch.Journal(path).create(run_id, target('node'))
    assert orch.Journal(path).unresolved()[0]['status'] == 'planned'


def test_unknown_result_is_not_success(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    journal = orch.Journal(tmp_path / 'ledger.db')
    run_id = str(uuid4())
    entry = target('node')
    journal.create(run_id, entry)
    monkeypatch.setattr(orch, 'read_public', lambda *args: {'id': entry['server_id']})
    def fails(*args: object) -> None:
        raise orch.RejectedRequest('SSH timeout')
    monkeypatch.setattr(orch, 'exchange', fails)
    orch.audit_target(journal, run_id, entry)
    assert journal.rows(run_id)[0]['status'] == 'pending_reconciliation'


def test_one_bad_target_does_not_break_other(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    journal = orch.Journal(tmp_path / 'ledger.db')
    run_id = str(uuid4())
    good, bad = target('good'), target('bad')
    for entry in (good, bad):
        journal.create(run_id, entry)
    monkeypatch.setattr(orch, 'read_public', lambda *args: {'id': good['server_id']})
    def exchange(*args: object) -> dict[str, str]:
        raise orch.RejectedRequest('Invalid agent signature')
    monkeypatch.setattr(orch, 'exchange', exchange)
    orch.audit_target(journal, run_id, bad)
    assert journal.rows(run_id)[0]['status'] == 'failed'
    # A separate legitimate response may finish successfully.
    monkeypatch.setattr(orch, 'check', lambda *args: None)
    monkeypatch.setattr(orch, 'exchange', lambda *args: {
        'status': 'success', 'server_id': good['server_id'],
        'request_id': str(uuid4()), 'result': {}})
    orch.audit_target(journal, run_id, good)
    assert {x['target']: x['status'] for x in journal.rows(run_id)} == {
        'bad': 'failed', 'good': 'success'}


def test_workers_bound() -> None:
    with pytest.raises(ValueError):
        orch.run(Path('/nonexistent'), Path('/tmp/unused.db'), 0)
