"""Safety and transaction tests for the P2 isolated fixture worker."""
from __future__ import annotations

from pathlib import Path
import sys

import pytest

TOOLS = Path(__file__).resolve().parents[1] / 'tools'
sys.path.insert(0, str(TOOLS))
from p2_fixture_engine import execute  # noqa: E402


def test_prepare_does_not_modify_fixture(tmp_path: Path) -> None:
    before = execute('initialize', root=tmp_path)['fixture_sha256']
    prepared = execute('prepare', payload='demo_a', root=tmp_path)
    assert prepared['status'] == 'prepared'
    assert prepared['fixture_sha256'] == before


def test_interrupted_apply_is_recoverable(tmp_path: Path) -> None:
    execute('initialize', root=tmp_path)
    txid = execute('prepare', payload='demo_a', root=tmp_path)['txid']
    assert execute('apply', txid=txid, payload='demo_a',
                   interrupt=True, root=tmp_path)['status'] == 'applying'
    assert execute('recover', root=tmp_path)['recovery'] == [
        {'id': txid, 'status': 'rolled_back'}]
    assert execute('unresolved', root=tmp_path)['unresolved'] == []


def test_verified_success(tmp_path: Path) -> None:
    execute('initialize', root=tmp_path)
    txid = execute('prepare', payload='demo_b', root=tmp_path)['txid']
    assert execute('apply', txid=txid, payload='demo_b', root=tmp_path)['status'] == 'success'


@pytest.mark.parametrize('kwargs', [
    {'action': 'apply', 'txid': 'not-a-uuid', 'payload': 'demo_a'},
    {'action': 'prepare', 'payload': '../../etc/shadow'},
    {'action': 'unknown'},
    {'action': 'recover', 'interrupt': True},
    {'action': 'unresolved', 'txid': 'unused'},
])
def test_invalid_operation_denied(tmp_path: Path, kwargs: dict) -> None:
    with pytest.raises(ValueError):
        execute(root=tmp_path, **kwargs)


def test_code_has_no_mutating_system_target() -> None:
    from p2_fixture_engine import STATE
    assert str(STATE) == '/var/lib/server-guardian/agent-p2-fixtures'
