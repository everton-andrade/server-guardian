"""Ubuntu VM integration test for SG02 signed evidence, no OS hardening."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from uuid import uuid4

from p1_lab import AGENT_DOC
from sg02_remote import remote_request, sign_remote
from sg00.identity import read_public
from sg00.sg02_bridge import canonical, make_request, verify_evidence
from p1_lab import CONTROLLER_STATE


def run(args: list[str]) -> None:
    result = subprocess.run(args, capture_output=True, timeout=180, check=False)
    if result.returncode:
        raise RuntimeError(
            f'Command failed (exit={result.returncode}): {args!r}\n'
            f'stdout:\n{result.stdout.decode(errors="replace")[-6000:]}\n'
            f'stderr:\n{result.stderr.decode(errors="replace")[-6000:]}'
        )


def main() -> int:
    try:
        run(['vagrant', 'rsync'])
        run(['vagrant', 'ssh', '-c',
             'sudo /bin/bash /vagrant/provisioning/11-sg02-ssh.sh'])
        print('PASS: SG02 installed without changing SSH keys or broker')
        agent = read_public(AGENT_DOC, 'agent')
        h = [hashlib.sha256(('sg02-ssh-acceptance-' + str(i)).encode()).hexdigest()
             for i in range(4)]
        execution = str(uuid4())
        req = make_request(CONTROLLER_STATE, agent['id'], execution, *h)
        first = remote_request(req)
        if first.returncode:
            raise RuntimeError('Remote signature rejected')
        bundle = json.loads(first.stdout)
        expected = {key: req[key] for key in ('server_id', 'execution_id',
                    'manifest_sha256', 'before_sha256', 'after_sha256',
                    'comparison_sha256')}
        if bundle['record']['request_id'] != req['request_id'] or not verify_evidence(bundle, agent, expected):
            raise RuntimeError('Evidence cannot be verified independently')
        print('PASS: Agent signature verified with pinned key and bound hashes')
        if remote_request(req).returncode == 0:
            raise RuntimeError('Replay accepted')
        print('PASS: replay rejected')
        bad = dict(req, before_sha256='f' * 64)
        if remote_request(bad).returncode == 0:
            raise RuntimeError('Tampered request accepted')
        print('PASS: tampered request rejected')
        unauth = dict(req, controller_id=str(uuid4()), request_id=str(uuid4()))
        if remote_request(unauth).returncode == 0:
            raise RuntimeError('Unknown Controller accepted')
        print('PASS: unknown Controller rejected')
        invalid = dict(bundle, record=dict(bundle['record'], after_sha256='e' * 64))
        if verify_evidence(invalid, agent, expected):
            raise RuntimeError('Tampered evidence verified')
        print('PASS: tampered evidence rejected')
        second = sign_remote(str(uuid4()), *h)
        if (second['record']['sequence'] != bundle['record']['sequence'] + 1
                or second['record']['previous_hash'] != bundle['record_sha256']):
            raise RuntimeError('Chain continuity failed')
        print('PASS: persistent evidence chain advanced')
        from p1_lab import signed_exchange
        if signed_exchange()['status'] != 'success':
            raise RuntimeError('P1 audit regression')
        print('PASS: signed P1 audit preserved')
        print('SG00_SG02_REMOTE=PASS signed=yes authorization_verified=no')
        print('NOTE: acceptance hashes are synthetic; not genuine M02 snapshots')
        return 0
    except (ValueError, KeyError, RuntimeError, OSError,
            subprocess.TimeoutExpired, TypeError) as exc:
        print(f'SG00_SG02_REMOTE=FAIL reason={type(exc).__name__}: {exc}',
              file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
