"""P2 broker: narrow contract, privileged boundary, and durable recovery."""
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from p2_privileged_broker import execute, STATE  # noqa: E402


def call(root: Path, action: str, **kwargs: object) -> dict[str, object]:
    return execute(action, root=root, require_root=False, **kwargs)


def test_root_policy_denies_non_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr('p2_privileged_broker.os.geteuid', lambda: 998)
    with pytest.raises(PermissionError):
        execute('initialize', root=STATE)


def test_root_policy_rejects_custom_path(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        execute('initialize', root=tmp_path)


@pytest.mark.parametrize('operation,kwargs', [
    ('apply', {'payload': 'lab_alpha', 'txid': 'oops'}),
    ('prepare', {'payload': '/etc/shadow'}),
    ('prepare', {'payload': '../lab_alpha'}),
    ('initialize', {'payload': 'lab_alpha'}),
    ('recover', {'interrupt': True}),
    ('command', {}),
    ('unresolved', {'txid': 'e3cc203c-90b3-4ebf-ae9f-e9f319d13808'}),
])
def test_invalid_actions(tmp_path: Path, operation: str, kwargs: dict) -> None:
    with pytest.raises(ValueError):
        call(tmp_path, operation, **kwargs)


def test_interrupted_root_fixture_rollback(tmp_path: Path) -> None:
    initial = call(tmp_path, 'initialize')['fixture_sha256']
    prepared = call(tmp_path, 'prepare', payload='lab_alpha')
    txid = prepared['txid']
    assert call(tmp_path, 'apply', txid=txid, payload='lab_alpha', interrupt=True)['status'] == 'applying'
    assert call(tmp_path, 'recover')['recovery'] == [{'id': txid, 'status': 'rolled_back'}]
    assert call(tmp_path, 'initialize')['fixture_sha256'] == initial


def test_root_fixture_commit(tmp_path: Path) -> None:
    call(tmp_path, 'initialize')
    txid = call(tmp_path, 'prepare', payload='lab_beta')['txid']
    assert call(tmp_path, 'apply', txid=txid, payload='lab_beta')['status'] == 'success'
    assert call(tmp_path, 'unresolved')['unresolved'] == []


def test_no_system_path_configured() -> None:
    assert str(STATE) == '/var/lib/server-guardian/p2-broker-lab'
