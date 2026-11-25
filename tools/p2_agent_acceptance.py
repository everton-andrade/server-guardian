"""Lab-only SSH P1 forced-command -> Agent -> P2 broker acceptance.

All operations are restricted to the existing fixed root-owned lab fixture.
"""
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
from p1_lab import AGENT_DOC, KNOWN_HOSTS, SSH_KEY, VAGRANT_CONFIG
from sg00.identity import read_public, verify
from p2_signed_policy import canonical


def run(args: list[str], body: bytes | None = None, *, timeout: int = 120):
    return subprocess.run(args, input=body, capture_output=True,
                          cwd=ROOT, check=False, timeout=timeout)


def ok(result: subprocess.CompletedProcess[bytes], label: str) -> bytes:
    if result.returncode:
        raise RuntimeError(f'{label}: exit {result.returncode}: '
                           + result.stderr.decode(errors='replace')[-260:])
    return result.stdout.strip()


def ssh(body: bytes, command: str | None = None):
    args = [
        'ssh', '-T', '-F', str(VAGRANT_CONFIG.resolve()),
        '-o', 'User=sgagent', '-o', 'IdentitiesOnly=yes',
        '-o', 'IdentityAgent=none', '-i', str(SSH_KEY.resolve()),
        '-o', 'StrictHostKeyChecking=yes',
        '-o', f'UserKnownHostsFile={KNOWN_HOSTS.resolve()}',
        '-o', 'GlobalKnownHostsFile=/dev/null', '-o', 'BatchMode=yes',
        '-o', 'UpdateHostKeys=no', '-o', 'ConnectTimeout=10', 'default',
    ]
    if command is not None:
        args.append(command)
    return run(args, body, timeout=40)


def verified(body: bytes, agent: dict[str, str]) -> dict:
    result = json.loads(ok(ssh(body), 'P2 signed SSH operation'))
    request = json.loads(body)
    signature = result.pop('signature')
    if (result.get('schema') != 'p2-agent-receipt-v1'
            or result.get('request_id') != request['request_id']
            or result.get('server_id') != agent['id']
            or result.get('broker_server_id') != request['server_id']
            or result.get('action') != request['action']
            or not isinstance(result.get('result'), dict)
            or result['result'].get('action') != request['action']
            or not verify(canonical(result), signature, agent)):
        raise RuntimeError('Invalid or unbound Agent receipt')
    return result


def rejected(body: bytes, label: str) -> None:
    result = ssh(body)
    if result.returncode == 0:
        raise RuntimeError(f'Unauthorized SSH operation accepted: {label}')
    print('PASS: ' + label)


def main() -> int:
    try:
        ok(run(['vagrant', 'rsync'], timeout=180), 'Vagrant sync')
        ok(run(['vagrant', 'ssh', '-c',
                'sudo bash /vagrant/provisioning/10-p2-agent-bridge.sh']),
           'Install restricted Agent bridge')
        print('PASS: fixed-command SSH bridge installed (no sudo for sgagent)')
        agent = read_public(AGENT_DOC, 'agent')
        from p1_lab import signed_exchange
        if signed_exchange()['status'] != 'success':
            raise RuntimeError('Legacy audit degraded')
        print('PASS: signed read-only audit remains functional')
        remote = run(['vagrant', 'ssh', '-c',
                      'sudo cat /var/lib/server-guardian/p2-broker-lab/p2-policy.json'])
        policy = json.loads(ok(remote, 'Broker public policy'))
        broker_id = policy['server_id']
        if verified(signed('unresolved', broker_id), agent)['result']['unresolved']:
            raise RuntimeError('Unresolved broker transactions')
        print('PASS: Agent-signed P2 status via restricted SSH and broker socket')
        prepared = verified(signed('prepare', broker_id, payload='lab_alpha'), agent)
        txid = prepared['result']['txid']
        if prepared['result']['status'] != 'prepared':
            raise RuntimeError('Backup not durable')
        applied = verified(signed('apply', broker_id, payload='lab_alpha', txid=txid), agent)
        if applied['result']['status'] != 'success':
            raise RuntimeError('Fixture commit unverified')
        print('PASS: signed prepare and verified fixed-fixture commit via Agent')
        replay = signed('unresolved', broker_id)
        verified(replay, agent)
        rejected(replay, 'replayed signed request denied')
        tampered = json.loads(signed('unresolved', broker_id))
        tampered['server_id'] = str(uuid4())
        rejected(canonical(tampered), 'tampered destination denied')
        rejected(b'{"schema":1,"schema":1}', 'duplicate JSON fields denied')
        rejected(b'{"operation":"apply"}', 'unknown protocol denied')
        if ssh(signed('unresolved', broker_id), 'id').returncode == 0:
            raise RuntimeError('Remote shell command accepted')
        print('PASS: arbitrary SSH command denied')
        if verified(signed('unresolved', broker_id), agent)['result']['unresolved']:
            raise RuntimeError('Transactions left unresolved')
        print('PASS: Agent-broker bridge fixture-only; no system hardening')
        return 0
    except (OSError, RuntimeError, ValueError, KeyError, subprocess.TimeoutExpired) as exc:
        print('ERROR: ' + str(exc), file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
