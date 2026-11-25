"""Offline security tests for fixed Lynis queue handoff; no APT invocation."""
from __future__ import annotations

import base64
import hashlib
import json
from pathlib import Path
from typing import Any
from types import SimpleNamespace
from uuid import uuid4

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
import pytest

from p2_signed_policy import canonical
from sg00_lynis_broker_receipts import DOMAIN, SCHEMA
from sg00_lynis_executor import decode_job, consume_one, ExecutorDenied
from sg00_lynis_queue import INTENT, identifier, write_new, QueueFailure


def valid_job() -> tuple[bytes, dict[str, str]]:
    secret = Ed25519PrivateKey.generate()
    public = secret.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    trusted = {'schema': 'sg00.p2-receipt-public.v1',
               'public_key': base64.b64encode(public).decode('ascii')}
    request = {'request_id': str(uuid4()), 'execution_id': str(uuid4()),
               'server_id': str(uuid4()), 'controller_id': str(uuid4()),
               'operation': 'package.install.lynis', 'approved_install': True}
    intent = {'schema': INTENT, 'request_id': request['request_id'],
              'execution_id': request['execution_id'],
              'operation': request['operation'], 'approved_install': True}
    unsigned = {'schema': SCHEMA, 'request_id': request['request_id'],
                'execution_id': request['execution_id'],
                'server_id': request['server_id'],
                'controller_id': request['controller_id'],
                'operation': request['operation'],
                'result_sha256': hashlib.sha256(canonical(intent)).hexdigest()}
    receipt = {**unsigned, 'signature': base64.b64encode(
        secret.sign(DOMAIN + canonical(unsigned))).decode('ascii')}
    return canonical({'request': request, 'intent': intent, 'receipt': receipt}), trusted


def test_authorized_intent():
    payload, trusted = valid_job()
    assert decode_job(payload, trusted)['approved_install'] is True


@pytest.mark.parametrize('field,value', [('operation', 'install.anything'),
                                          ('approved_install', False)])
def test_changed_intent_rejected(field, value):
    payload, trusted = valid_job()
    job = json.loads(payload)
    job['intent'][field] = value
    with pytest.raises(ExecutorDenied):
        decode_job(canonical(job), trusted)


def test_changed_request_rejected():
    payload, trusted = valid_job()
    job = json.loads(payload)
    job['request']['server_id'] = str(uuid4())
    with pytest.raises(ExecutorDenied):
        decode_job(canonical(job), trusted)


def test_changed_signature_rejected():
    payload, trusted = valid_job()
    job = json.loads(payload)
    job['receipt']['signature'] = base64.b64encode(b'Z' * 64).decode()
    with pytest.raises(ExecutorDenied):
        decode_job(canonical(job), trusted)


def test_invalid_id_rejected():
    with pytest.raises(QueueFailure):
        identifier('../foo')


def test_write_exclusive(tmp_path: Path):
    location = tmp_path / 'test.json'
    write_new(location, b'first')
    assert location.read_bytes() == b'first'
    with pytest.raises(FileExistsError):
        write_new(location, b'second')
    assert location.read_bytes() == b'first'


def _mock_job_owner(monkeypatch: pytest.MonkeyPatch, path: Path, uid: int) -> None:
    """Simulate root-owned job metadata only; never bypass production checks."""
    actual_lstat = Path.lstat
    claimed = path.parent.parent / 'processing' / path.name

    def fixture_lstat(self: Path, *args: Any, **kwargs: Any) -> Any:
        info = actual_lstat(self, *args, **kwargs)
        if self != claimed:
            return info
        return SimpleNamespace(st_uid=uid, st_mode=info.st_mode,
                               st_size=info.st_size)

    monkeypatch.setattr(Path, 'lstat', fixture_lstat)


def test_worker_once(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    for name in ('jobs', 'processing', 'results'):
        (tmp_path / name).mkdir()
    job, key = valid_job()
    request_id = json.loads(job)['request']['request_id']
    path = tmp_path / 'jobs' / (request_id + '.json')
    write_new(path, job)
    _mock_job_owner(monkeypatch, path, 0)
    calls = []

    def install():
        calls.append(1)
        return {'schema': 'sg00.lynis-install.v1', 'status': 'installed'}

    consume_one(path, queue=tmp_path, trusted=key, install=install)
    assert calls == [1]
    result = json.loads((tmp_path / 'results' / path.name).read_text())
    assert result['request_id'] == request_id
    assert result['result']['status'] == 'installed'
    assert not path.exists()


def test_worker_rejects_invalid_intent_without_executing(tmp_path: Path):
    for name in ('jobs', 'processing', 'results'):
        (tmp_path / name).mkdir()
    job, key = valid_job()
    data = json.loads(job)
    data['intent']['approved_install'] = False
    request_id = data['request']['request_id']
    path = tmp_path / 'jobs' / (request_id + '.json')
    write_new(path, canonical(data))
    called = []
    consume_one(path, queue=tmp_path, trusted=key, install=lambda: called.append(1))
    assert not called
    output = json.loads((tmp_path / 'results' / path.name).read_text())
    assert output['result']['status'] == 'failed'


def test_worker_rejects_non_root_owned_job(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
):
    for name in ('jobs', 'processing', 'results'):
        (tmp_path / name).mkdir()
    job, key = valid_job()
    request_id = json.loads(job)['request']['request_id']
    path = tmp_path / 'jobs' / (request_id + '.json')
    write_new(path, job)
    _mock_job_owner(monkeypatch, path, 1000)
    calls = []
    consume_one(path, queue=tmp_path, trusted=key,
                install=lambda: calls.append(1))
    assert calls == []
    result = json.loads((tmp_path / 'results' / path.name).read_text())
    assert result['result']['status'] == 'failed'
    assert result['result']['error'] == 'ExecutorDenied'


def test_signed_audit_intent(tmp_path: Path):
    for name in ('jobs', 'processing', 'results'):
        (tmp_path / name).mkdir()
    # Generate correctly signed audit intent from the same test signer.
    body, trusted = valid_job()
    job = json.loads(body)
    job['request']['operation'] = 'audit.lynis.run'
    job['request']['approved_install'] = False
    job['intent']['operation'] = 'audit.lynis.run'
    job['intent']['approved_install'] = False
    # Must not accept a changed operation with the old broker signature.
    with pytest.raises(ExecutorDenied):
        decode_job(canonical(job), trusted)
