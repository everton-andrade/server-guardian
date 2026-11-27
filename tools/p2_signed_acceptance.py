"""Host acceptance test: Controller signatures -> root-only laboratory broker.

The privileged transport is intentionally the Vagrant administration channel.
It is NOT yet a production Agent-to-broker privilege bridge.
"""
from __future__ import annotations

import base64
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import secrets
import subprocess
import sys
from uuid import uuid4

ROOT = Path(__file__).resolve().parent.parent
CONTROLLER = Path.home() / '.local/state/sg00-controller-lab-v03'
GATEWAY = '/opt/server-guardian/p2-broker/p2_signed_gateway.py'
PYTHON = '/opt/server-guardian/agent-venv/bin/python'


def run(args: list[str], *, data: bytes | None = None,
        timeout: int = 90) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(args, cwd=ROOT, input=data, capture_output=True,
                          check=False, timeout=timeout)


def remote(command: str, *, data: bytes | None = None) -> subprocess.CompletedProcess[bytes]:
    return run(['vagrant', 'ssh', '-c', command], data=data)


def signed(action: str, server_id: str, *, payload: str | None = None,
           txid: str | None = None) -> bytes:
    sys.path.insert(0, str(ROOT / 'sg-module00-controller-agent-v0.1'))
    from sg00.identity import read_public, sign
    from p2_signed_policy import canonical

    controller = read_public(CONTROLLER / 'identity.json', 'controller')
    issued = datetime.now(timezone.utc)
    request = {
        'schema': 1,
        'request_id': str(uuid4()),
        'controller_id': controller['id'],
        'server_id': server_id,
        'action': action,
        'payload': payload,
        'txid': txid,
        'issued_at': issued.isoformat(timespec='microseconds').replace('+00:00', 'Z'),
        'expires_at': (issued + timedelta(seconds=90)).isoformat(
            timespec='microseconds').replace('+00:00', 'Z'),
        'nonce': secrets.token_hex(24),
    }
    request['signature'] = sign(canonical(request), CONTROLLER)
    return canonical(request) + b'\n'


def gateway(body: bytes) -> subprocess.CompletedProcess[bytes]:
    # Administrative transport only for laboratory validation.
    return remote(f'sudo {PYTHON} {GATEWAY}', data=body)


def valid(body: bytes) -> dict[str, object]:
    result = gateway(body)
    if result.returncode:
        raise RuntimeError('Valid signed fixture operation rejected: '
                           + result.stderr.decode(errors='replace')[-400:])
    return json.loads(result.stdout)


def denied(body: bytes, reason: str) -> None:
    if gateway(body).returncode == 0:
        raise RuntimeError('Unauthorized operation permitted: ' + reason)
    print('PASS: ' + reason)


def main() -> int:
    try:
        sync = run(['vagrant', 'rsync'], timeout=180)
        if sync.returncode:
            raise RuntimeError('Vagrant sync failed')
        installation = remote('sudo /bin/bash /vagrant/provisioning/08-p2-signed.sh')
        if installation.returncode:
            raise RuntimeError('Signed broker install failed: '
                               + installation.stderr.decode(errors='replace')[-500:])
        print('PASS: signed gateway installed root-only')
        state = remote('sudo cat /var/lib/server-guardian/p2-broker-lab/p2-policy.json')
        if state.returncode:
            raise RuntimeError('Unable to read broker public policy')
        server_id = json.loads(state.stdout)['server_id']
        status = valid(signed('unresolved', server_id))
        if status['result']['unresolved']:
            raise RuntimeError('Existing unresolved transactions; manual review required')
        print('PASS: fresh signed status permitted')
        prepared = valid(signed('prepare', server_id, payload='lab_alpha'))
        txid = prepared['result']['txid']
        if prepared['result']['status'] != 'prepared':
            raise RuntimeError('Prepare did not persist')
        print('PASS: signed prepare, durable backup')
        committed = valid(signed('apply', server_id, payload='lab_alpha', txid=txid))
        if committed['result']['status'] != 'success':
            raise RuntimeError('Commit not verified')
        print('PASS: signed apply, root broker verified fixture commit')
        replay = signed('unresolved', server_id)
        valid(replay)
        denied(replay, 'signed request replay rejected')
        altered = bytearray(signed('unresolved', server_id))
        request = json.loads(altered)
        request['server_id'] = str(uuid4())
        denied(json.dumps(request).encode(), 'altered target/signature rejected')
        denied(signed('apply', server_id, payload='lab_beta', txid=str(uuid4()))[:-1].replace(
            b'"lab_beta"', b'"/etc/shadow"'), 'unapproved payload rejected')
        denied(b'{"broken":true}', 'malformed or incomplete schema rejected')
        blocked = remote(f'sudo runuser -u sgagent -- {PYTHON} {GATEWAY}')
        if blocked.returncode == 0:
            raise RuntimeError('Unprivileged user executed root-only gateway')
        print('PASS: sgagent cannot execute signed gateway directly')
        no_sudo = remote('sudo -n -l -U sgagent')
        if b'not allowed to run sudo' not in no_sudo.stdout + no_sudo.stderr:
            raise RuntimeError('Check sgagent sudo grants manually')
        print('PASS: sgagent remains without sudo grants')
        if valid(signed('unresolved', server_id))['result']['unresolved']:
            raise RuntimeError('Transactions remain unresolved')
        print('PASS: P2 signed authorization verified; fixture-only and no hardening')
        return 0
    except (RuntimeError, OSError, ValueError, KeyError, subprocess.TimeoutExpired) as exc:
        print(f'ERROR: {exc}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
