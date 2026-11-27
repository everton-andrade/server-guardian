"""End-to-end acceptance: signed host envelope -> sgagent -> root socket broker."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
from uuid import uuid4

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'sg-module00-controller-agent-v0.1'))
sys.path.insert(0, str(ROOT / 'tools'))
from p2_signed_acceptance import signed

PYTHON = '/opt/server-guardian/agent-venv/bin/python'
CLIENT = '/opt/server-guardian/p2_socket_client.py'
FIXED = f'{PYTHON} {CLIENT}'
SOCKET = '/run/server-guardian/p2-broker.sock'


def command(args: list[str], *, data: bytes | None = None, timeout: int = 90):
    return subprocess.run(args, cwd=ROOT, input=data, capture_output=True,
                          check=False, timeout=timeout)


def ssh(remote_command: str, *, data: bytes | None = None):
    return command(['vagrant', 'ssh', '-c', remote_command], data=data)


def as_agent(data: bytes):
    return ssh(f'sudo runuser -u sgagent -- {FIXED}', data=data)


def ensure(result, label: str):
    if result.returncode:
        raise RuntimeError(f'{label}: command returned {result.returncode}: '
                           + result.stderr.decode(errors='replace')[-250:])
    return result.stdout


def valid(data: bytes) -> dict:
    response = json.loads(ensure(as_agent(data), 'signed request'))
    if 'request_id' not in response or not isinstance(response.get('result'), dict):
        raise RuntimeError('Unexpected gateway response')
    return response


def denied(data: bytes, label: str) -> None:
    result = as_agent(data)
    if result.returncode == 0:
        raise RuntimeError('Unauthorized request accepted: ' + label)
    print('PASS: ' + label)


def main() -> int:
    try:
        ensure(command(['vagrant', 'rsync'], timeout=180), 'sync')
        ensure(ssh('sudo /bin/bash /vagrant/provisioning/09-p2-socket.sh'), 'install')
        print('PASS: P2 root broker socket enabled with sgagent-only access')
        policy = json.loads(ensure(ssh('sudo cat /var/lib/server-guardian/p2-broker-lab/p2-policy.json'), 'policy'))
        server_id = policy['server_id']
        current = valid(signed('unresolved', server_id))
        if current['result']['unresolved']:
            raise RuntimeError('Unresolved broker transactions; manual intervention required')
        print('PASS: sgagent forwards valid Controller signature through Unix socket')
        prepared = valid(signed('prepare', server_id, payload='lab_beta'))
        txid = prepared['result']['txid']
        if prepared['result']['status'] != 'prepared':
            raise RuntimeError('Backup was not prepared')
        print('PASS: broker persisted signed prepare + backup')
        applied = valid(signed('apply', server_id, payload='lab_beta', txid=txid))
        if applied['result']['status'] != 'success':
            raise RuntimeError('Transaction not verified')
        print('PASS: signed transaction verified through peer-checked socket')
        replay = signed('unresolved', server_id)
        valid(replay)
        denied(replay, 'replayed signed envelope denied')
        denied(b'{"not":"signed"}', 'unsigned envelope denied')
        bad = json.loads(signed('unresolved', server_id))
        bad['server_id'] = str(uuid4())
        denied(json.dumps(bad).encode(), 'tampered destination denied')
        other = ssh(f'{FIXED}', data=signed('unresolved', server_id))
        if other.returncode == 0:
            raise RuntimeError('vagrant user accessed restricted socket')
        print('PASS: vagrant account blocked by Unix socket permissions')
        no_sudo = ssh('sudo -n -l -U sgagent')
        if b'not allowed to run sudo' not in no_sudo.stdout + no_sudo.stderr:
            raise RuntimeError('Unexpected sudo permission status; inspect manually')
        print('PASS: sgagent remains without sudo grants')
        if valid(signed('unresolved', server_id))['result']['unresolved']:
            raise RuntimeError('Unresolved transactions after test')
        print('PASS: root broker socket / signed authorization fixture-only; no hardening')
        return 0
    except (RuntimeError, OSError, ValueError, KeyError, subprocess.TimeoutExpired) as exc:
        print(f'ERROR: {exc}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
