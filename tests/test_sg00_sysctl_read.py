"""SG03_SYSCTL_READ_V1 safety, signature, replay and broker routing tests."""
from __future__ import annotations

import base64
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import secrets
import stat
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
import pytest

from p2_signed_policy import Denied, canonical
from sg00_sysctl_policy import DOMAIN, PURPOSE, OPERATION, authorize
from sg00_sysctl_read import SysctlReadDenied, read_parameter
from sg00_sysctl_runtime import evaluate_sysctl


def _prepare(root: Path) -> tuple[Ed25519PrivateKey, dict[str, str]]:
    key = Ed25519PrivateKey.generate()
    public = base64.b64encode(key.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw)).decode()
    policy = {'controller_id': str(uuid4()), 'server_id': str(uuid4()),
              'controller_public_key': public}
    (root / 'p2-policy.json').write_bytes(canonical(policy))
    return key, policy


def _signed(key: Ed25519PrivateKey, policy: dict[str, str],
            parameter: str = 'fs.protected_hardlinks', **override: object) -> bytes:
    now = datetime.now(timezone.utc)
    unsigned: dict[str, object] = {
        'schema': 1, 'purpose': PURPOSE, 'operation': OPERATION,
        'parameter': parameter, 'request_id': str(uuid4()),
        'execution_id': str(uuid4()),
        'controller_id': policy['controller_id'], 'server_id': policy['server_id'],
        'issued_at': now.isoformat().replace('+00:00', 'Z'),
        'expires_at': (now + timedelta(seconds=60)).isoformat().replace('+00:00', 'Z'),
        'nonce': secrets.token_hex(24),
    }
    unsigned.update(override)
    signature = key.sign(DOMAIN + canonical(unsigned))
    return canonical({**unsigned, 'signature': base64.b64encode(signature).decode()})


def test_allowed_signed_read_and_consumed_nonce(tmp_path: Path) -> None:
    key, policy = _prepare(tmp_path)
    body = _signed(key, policy)
    result = authorize(body, tmp_path, require_root=False)
    assert result['parameter'] == 'fs.protected_hardlinks'
    with pytest.raises(Denied, match='replay'):
        authorize(body, tmp_path, require_root=False)


def test_unapproved_parameter_rejected(tmp_path: Path) -> None:
    key, policy = _prepare(tmp_path)
    with pytest.raises(Denied, match='parameter'):
        authorize(_signed(key, policy, 'kernel.hostname'), tmp_path,
                  require_root=False)


def test_wrong_server_rejected(tmp_path: Path) -> None:
    key, policy = _prepare(tmp_path)
    with pytest.raises(Denied, match='Identity'):
        authorize(_signed(key, policy, server_id=str(uuid4())), tmp_path,
                  require_root=False)


def test_wrong_controller_rejected(tmp_path: Path) -> None:
    key, policy = _prepare(tmp_path)
    with pytest.raises(Denied, match='Identity'):
        authorize(_signed(key, policy, controller_id=str(uuid4())), tmp_path,
                  require_root=False)


def test_expired_rejected(tmp_path: Path) -> None:
    key, policy = _prepare(tmp_path)
    issued = datetime.now(timezone.utc) - timedelta(minutes=5)
    with pytest.raises(Denied, match='Expired'):
        authorize(_signed(key, policy,
                          issued_at=issued.isoformat().replace('+00:00', 'Z'),
                          expires_at=(issued + timedelta(seconds=30)).isoformat().replace('+00:00', 'Z')),
                  tmp_path, require_root=False)


def test_tamper_rejected(tmp_path: Path) -> None:
    key, policy = _prepare(tmp_path)
    data = json.loads(_signed(key, policy))
    data['parameter'] = 'fs.protected_symlinks'
    with pytest.raises(Denied, match='Signature'):
        authorize(canonical(data), tmp_path, require_root=False)


def test_unsigned_rejected(tmp_path: Path) -> None:
    key, policy = _prepare(tmp_path)
    data = json.loads(_signed(key, policy))
    data.pop('signature')
    with pytest.raises(Denied):
        authorize(canonical(data), tmp_path, require_root=False)


def test_duplicate_keys_rejected(tmp_path: Path) -> None:
    _prepare(tmp_path)
    with pytest.raises(Denied, match='Duplicate'):
        authorize(b'{"schema":1,"schema":1}', tmp_path, require_root=False)


def test_never_accept_arbitrary_paths() -> None:
    for name in ('/etc/shadow', 'fs/protected_hardlinks',
                 'fs.protected_hardlinks/../hostname', 'fs.protected_hardlinks\x00'):
        with pytest.raises(SysctlReadDenied):
            read_parameter(name)


def test_real_procfs_value_is_bounded() -> None:
    parameters = ('fs.protected_hardlinks', 'fs.protected_symlinks')
    for name in parameters:
        path = Path('/proc/sys/fs') / name.removeprefix('fs.')
        if not path.is_file() or path.stat().st_uid != 0:
            pytest.skip(f'Real procfs integration requires a root-owned parameter: {name}')
    for name in parameters:
        result = read_parameter(name)
        assert result['parameter'] == name
        assert result['value'] in (0, 1)
        assert result['changed'] is False


def test_symlink_denied(monkeypatch: pytest.MonkeyPatch) -> None:
    import sg00_sysctl_read as target
    original = target.os.open

    def reject_open(*args: object, **kwargs: object) -> int:
        if args[0] == 'protected_hardlinks':
            raise OSError('symlink forbidden')
        return original(*args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(target.os, 'open', reject_open)
    with pytest.raises(SysctlReadDenied):
        read_parameter('fs.protected_hardlinks')


def test_broker_does_not_read_without_authorization() -> None:
    with patch('sg00_sysctl_runtime.authorize', side_effect=Denied('missing')):
        with pytest.raises(Denied):
            evaluate_sysctl(b'unsigned', require_root=False,
                            read_fn=lambda _: pytest.fail('read before auth'))


def test_runtime_returns_only_whitelisted_value() -> None:
    req = {'request_id': str(uuid4()), 'execution_id': str(uuid4()), 'controller_id': str(uuid4()),
           'server_id': str(uuid4()), 'operation': OPERATION,
           'parameter': 'fs.protected_hardlinks'}
    with patch('sg00_sysctl_runtime.authorize', return_value=req):
        result = evaluate_sysctl(b'authorized', require_root=False,
                                read_fn=lambda p: {
                                    'schema': 'sg00.sysctl-read-value.v1',
                                    'parameter': p, 'value': 1,
                                    'changed': False, 'source': 'procfs'})
    assert result['result']['value'] == 1
    assert 'broker_receipt' not in result


def test_runtime_rejects_mismatched_parameter() -> None:
    req = {'request_id': str(uuid4()), 'execution_id': str(uuid4()), 'controller_id': str(uuid4()),
           'server_id': str(uuid4()), 'operation': OPERATION,
           'parameter': 'fs.protected_hardlinks'}
    with patch('sg00_sysctl_runtime.authorize', return_value=req):
        with pytest.raises(Denied, match='result'):
            evaluate_sysctl(b'authorized', require_root=False,
                            read_fn=lambda _: {
                                'schema': 'sg00.sysctl-read-value.v1',
                                'parameter': 'fs.protected_symlinks', 'value': 1,
                                'changed': False, 'source': 'procfs'})


def test_socket_route_and_peer_restriction() -> None:
    from p2_socket_bridge import evaluate
    body = canonical({'purpose': PURPOSE})
    with patch('p2_socket_bridge.evaluate_sysctl', return_value={'status': 'ok'}):
        assert evaluate(body, 1001, allowed_uid=1001) == {'status': 'ok'}
    with pytest.raises(Denied):
        evaluate(body, 1002, allowed_uid=1001)


def test_agent_classifies_only_exact_contract() -> None:
    from p2_agent_entry import classify, Rejected
    key = Ed25519PrivateKey.generate()
    policy = {'controller_id': str(uuid4()), 'server_id': str(uuid4())}
    body = _signed(key, policy)
    assert classify(body)[0] == 'sysctl'
    bad = json.loads(body)
    bad['command'] = 'cat /etc/shadow'
    with pytest.raises(Rejected):
        classify(canonical(bad))


def test_agent_rejects_wrong_broker_binding() -> None:
    from p2_agent_entry import _sysctl_receipt, Rejected
    req = {'request_id': 'a', 'execution_id': 'd', 'controller_id': 'b', 'server_id': 'c',
           'operation': OPERATION, 'parameter': 'fs.protected_hardlinks'}
    with pytest.raises(Rejected):
        _sysctl_receipt(Path('/unneeded'), req, {'schema': 'sg00.sysctl-broker-result.v1',
                       'request_id': 'mismatch'})


def test_read_deadline_exceeded(monkeypatch: pytest.MonkeyPatch) -> None:
    import sg00_sysctl_read as target

    ticks = iter((1.0, 4.0))
    with monkeypatch.context() as mocked:
        mocked.setattr(target.os, 'open', lambda *args, **kwargs: 123)
        mocked.setattr(target.os, 'close', lambda _fd: None)
        mocked.setattr(target.os, 'read', lambda _fd, _size: b'1\n')
        mocked.setattr(target.os, 'fstat', lambda _fd: SimpleNamespace(
            st_mode=stat.S_IFREG | 0o644, st_uid=0,
        ))
        with pytest.raises(SysctlReadDenied, match='deadline'):
            read_parameter('fs.protected_hardlinks', clock=lambda: next(ticks))


def test_non_root_procfs_object_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    import sg00_sysctl_read as target

    with monkeypatch.context() as mocked:
        mocked.setattr(target.os, 'open', lambda *args, **kwargs: 123)
        mocked.setattr(target.os, 'close', lambda _fd: None)
        mocked.setattr(target.os, 'fstat', lambda _fd: SimpleNamespace(
            st_mode=stat.S_IFREG | 0o644, st_uid=65534,
        ))
        with pytest.raises(SysctlReadDenied, match='Unsafe sysctl read'):
            read_parameter('fs.protected_hardlinks')


def test_broker_socket_unavailable_fails_closed(monkeypatch: pytest.MonkeyPatch) -> None:
    import p2_socket_client

    def unavailable(*args: object, **kwargs: object) -> None:
        raise ConnectionRefusedError('simulated broker outage')

    monkeypatch.setattr(p2_socket_client.socket.socket, 'connect', unavailable)
    with pytest.raises(ConnectionRefusedError):
        p2_socket_client.exchange(b'{}')
