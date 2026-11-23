"""Check original and candidate trees against shared temporary lab state."""
from __future__ import annotations

import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory


def initialize(state: Path) -> None:
    from sg00.identity import identity_create
    from transaction_lab import LabTransactions

    controller = identity_create(state / 'controller', 'controller')
    agent = state / 'agent'
    identity_create(agent, 'agent')
    (agent / 'controller.json').write_text(json.dumps(controller), encoding='utf-8')
    transactions = LabTransactions(state / 'broker')
    transactions.initialize_fixture()
    payload = b'upgrade=fixture\n'
    transaction = transactions.prepare(payload)
    transactions.apply(transaction, payload, interrupt_after_write=True)
    (state / 'transaction').write_text(transaction, encoding='ascii')


def finish(state: Path) -> None:
    from transaction_lab import LabTransactions

    manager = LabTransactions(state / 'broker')
    transaction = (state / 'transaction').read_text(encoding='ascii')
    assert manager.status(transaction) == 'applying'
    assert manager.recover() == [{'id': transaction, 'status': 'rolled_back'}]
    assert manager.target.read_bytes() == b'baseline=secure\n'
    assert not manager.unresolved()


def make_request(state: Path) -> None:
    from server_guardian_core.canonical import canonical_json
    from sg00.identity import read_public
    from sg00.security import request_new

    public = read_public(state / 'agent' / 'identity.json', 'agent')
    request = request_new(state / 'controller', public)
    sys.stdout.buffer.write(canonical_json(request) + b'\n')


def verify(state: Path) -> None:
    from server_guardian_core.models import RequestEnvelope
    from sg00.identity import read_public
    from sg00.security import verify_response

    capture = json.load(sys.stdin)
    request = RequestEnvelope.model_validate_json(capture['request'], strict=True)
    public = read_public(state / 'agent' / 'identity.json', 'agent')
    result = verify_response(capture['response'].encode('utf-8'), request, public)
    assert result['status'] == 'success'
    print(json.dumps(result))


def run(root: Path, arguments: list[str], payload: bytes | None = None,
        *, check: bool = True) -> subprocess.CompletedProcess[bytes]:
    environment = os.environ.copy()
    environment['PYTHONDONTWRITEBYTECODE'] = '1'
    environment['PYTHONPATH'] = os.pathsep.join(map(str, (
        root, root / 'tools', root / 'sg-module00-controller-agent-v0.1',
    )))
    return subprocess.run(
        [sys.executable, *arguments], input=payload, env=environment, cwd=root,
        capture_output=True, timeout=15, check=check,
    )


def exercise(original: Path, candidate: Path, state: Path) -> None:
    worker = str(Path(__file__).resolve())
    agent = ['-m', 'sg00.agent', '--state', str(state / 'agent')]
    run(original, [worker, 'initialize', str(state)])
    original_request = run(original, [worker, 'request', str(state)]).stdout
    original_response = run(original, agent, original_request).stdout

    replay = run(candidate, agent, original_request, check=False)
    assert replay.returncode and b'Replay detected' in replay.stderr

    fresh_request = run(original, [worker, 'request', str(state)]).stdout
    fresh_response = run(candidate, agent, fresh_request).stdout
    upgraded_request = run(candidate, [worker, 'request', str(state)]).stdout
    upgraded_response = run(candidate, agent, upgraded_request).stdout
    manifests = []
    for root, request, response in (
        (candidate, original_request, original_response),
        (original, fresh_request, fresh_response),
        (candidate, upgraded_request, upgraded_response),
    ):
        capture = json.dumps({'request': request.decode(), 'response': response.decode()})
        verified = run(root, [worker, 'verify', str(state)], capture.encode()).stdout
        manifests.append(json.loads(verified))
    for previous, current in zip(manifests, manifests[1:]):
        assert (
            current['result']['evidence_manifest']['previous_hash']
            == previous['evidence_manifest_hash']
        )
    run(candidate, [worker, 'finish', str(state)])
    for database in (
        state / 'agent' / 'replay.sqlite3',
        state / 'agent' / 'evidence-chain.sqlite3',
        state / 'broker' / 'transactions.sqlite3',
    ):
        with closing(sqlite3.connect(database)) as connection:
            assert connection.execute('PRAGMA integrity_check').fetchone() == ('ok',)


def main() -> None:
    actions = {
        'initialize': initialize, 'request': make_request,
        'verify': verify, 'finish': finish,
    }
    if len(sys.argv) == 3 and sys.argv[1] in actions:
        actions[sys.argv[1]](Path(sys.argv[2]))
        return

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('original', type=Path)
    parser.add_argument('candidate', type=Path)
    args = parser.parse_args()
    try:
        with TemporaryDirectory(prefix='sg-upgrade-') as directory:
            exercise(args.original.resolve(), args.candidate.resolve(), Path(directory))
    except subprocess.CalledProcessError as error:
        sys.stderr.buffer.write(error.stderr or b'Compatibility subprocess failed.\n')
        raise SystemExit(1) from error
    print('PASS: mixed-version audit, old evidence, replay and fixture recovery.')


if __name__ == '__main__':
    main()
