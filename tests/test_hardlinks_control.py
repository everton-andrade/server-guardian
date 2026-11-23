"""Durable transitions for the fixed, runtime-only hardlinks control."""
from pathlib import Path
import sqlite3

import pytest
from p2_signed_policy import Denied
from sg_hardlinks import transition


def test_crash_and_recovery(tmp_path: Path):
    path = tmp_path / 'state.sqlite3'
    state = [0]
    request = {'operation': 'apply', 'execution_id': 'one'}

    def crash(value):
        state[0] = value
        raise OSError('interrupted after kernel write')

    with sqlite3.connect(path) as db, pytest.raises(OSError):
        transition(db, request, 'boot1', lambda: state[0], crash)
    assert state == [1]
    request['operation'] = 'rollback'
    with sqlite3.connect(path) as db:
        result = transition(db, request, 'boot1', lambda: state[0],
                            lambda value: state.__setitem__(0, value))
    assert state == [0]
    assert result['phase'] == 'restored'


def test_preexisting_setting_is_preserved():
    with sqlite3.connect(':memory:') as db:
        for action in ('apply', 'apply', 'rollback'):
            result = transition(db, {'execution_id': 'one', 'operation': action},
                                'boot1', lambda: 1, lambda _: pytest.fail('unexpected write'))
            assert result['phase'] == 'compliant'


def test_old_boot_cannot_restore():
    with sqlite3.connect(':memory:') as db:
        request = {'operation': 'apply', 'execution_id': 'one'}
        transition(db, request, 'boot1', lambda: 1, lambda _: pytest.fail())
        with pytest.raises(Denied, match='this boot'):
            transition(db, dict(request, operation='rollback'), 'boot2', lambda: 1,
                       lambda _: pytest.fail('unexpected write'))
