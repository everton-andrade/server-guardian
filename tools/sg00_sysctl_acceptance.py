"""Live SG00 SG03 read-only acceptance over existing forced SSH and P2 socket."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import secrets
import subprocess
import sys
from typing import Any
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'sg-module00-controller-agent-v0.1'))
sys.path.insert(0, str(ROOT / 'tools'))

from p1_lab import AGENT_DOC, signed_exchange
from p2_agent_acceptance import ok, run, ssh
from p2_signed_policy import canonical
from sg00.identity import read_public, sign, verify
from sg00_lynis_broker_receipts import verify as verify_broker
from sg00_lynis_p3d_acceptance import CONTROLLER_STATE
from sg00_sysctl_policy import DOMAIN, OPERATION, PURPOSE


def request(server_id: str, parameter: str, **override: object) -> bytes:
    controller = read_public(CONTROLLER_STATE / 'identity.json', 'controller')
    now = datetime.now(timezone.utc)
    unsigned: dict[str, Any] = {
        'schema': 1, 'purpose': PURPOSE,
        'operation': OPERATION, 'parameter': parameter,
        'request_id': str(uuid4()), 'execution_id': str(uuid4()),
        'controller_id': controller['id'], 'server_id': server_id,
        'issued_at': now.isoformat(timespec='microseconds').replace('+00:00', 'Z'),
        'expires_at': (now + timedelta(seconds=90)).isoformat(
            timespec='microseconds').replace('+00:00', 'Z'),
        'nonce': secrets.token_hex(24),
    }
    unsigned.update(override)
    signature = sign(DOMAIN + canonical(unsigned), CONTROLLER_STATE)
    return canonical({**unsigned, 'signature': signature}) + b'\n'


def authenticated(
    body: bytes, agent: dict[str, str], broker_pin: dict[str, str],
) -> dict[str, Any]:
    raw = json.loads(ok(ssh(body), 'Authorized sysctl read'))
    request_doc = json.loads(body)
    if not isinstance(raw, dict):
        raise RuntimeError('Invalid Agent receipt')
    unsigned = dict(raw)
    signature = unsigned.pop('signature')
    broker = unsigned.get('broker_result')
    expected = ('request_id', 'execution_id', 'operation', 'parameter')
    if (unsigned.get('schema') != 'sg00.sysctl-agent-result.v1'
            or unsigned.get('server_id') != agent['id']
            or unsigned.get('broker_server_id') != request_doc['server_id']
            or any(unsigned.get(k) != request_doc[k] for k in expected)
            or not isinstance(broker, dict)
            or broker.get('schema') != 'sg00.sysctl-broker-result.v1'
            or broker.get('controller_id') != request_doc['controller_id']
            or broker.get('server_id') != request_doc['server_id']
            or any(broker.get(k) != request_doc[k] for k in expected)
            or not isinstance(broker.get('result'), dict)
            or not verify(canonical(unsigned), signature, agent)):
        raise RuntimeError('Agent identity or binding unverified')
    value = broker['result']
    if (value.get('schema') != 'sg00.sysctl-read-value.v1'
            or value.get('parameter') != request_doc['parameter']
            or type(value.get('value')) is not int
            or value['value'] not in (0, 1)
            or value.get('changed') is not False
            or value.get('source') != 'procfs'
            or not verify_broker(broker.get('broker_receipt'),
                                 request_doc, value, broker_pin)):
        raise RuntimeError('Root broker receipt unverified')
    return value


def denied(body: bytes, label: str) -> None:
    if ssh(body).returncode == 0:
        raise RuntimeError('Unexpected authorization acceptance: ' + label)
    print('PASS: ' + label)


def _manual(parameter: str) -> int:
    cmd = 'sudo cat /proc/sys/fs/' + parameter.removeprefix('fs.')
    result = ok(run(['vagrant', 'ssh', '-c', cmd], timeout=30),
                'Read current procfs value')
    value = result.decode('ascii').strip()
    if value not in {'0', '1'}:
        raise RuntimeError('Unexpected manual procfs value')
    return int(value)


def main() -> int:
    try:
        original = {name: _manual(name) for name in (
            'fs.protected_hardlinks', 'fs.protected_symlinks')}
        ok(run(['vagrant', 'rsync'], timeout=180), 'Synchronize Vagrant files')
        print(ok(run(['vagrant', 'ssh', '-c',
                      'sudo bash /vagrant/provisioning/17-sg03-sysctl-read.sh'],
                     timeout=120), 'Install read-only SG03 route').decode())
        policy = json.loads(ok(run(['vagrant', 'ssh', '-c',
            'sudo cat /var/lib/server-guardian/p2-broker-lab/p2-policy.json'],
            timeout=30), 'Read public broker policy'))
        broker_pin = json.loads(ok(run(['vagrant', 'ssh', '-c',
            'sudo /opt/server-guardian/agent-venv/bin/python '
            '/opt/server-guardian/p2-broker/p2_attested_gateway.py public'],
            timeout=30), 'Broker public key'))
        agent = read_public(AGENT_DOC, 'agent')
        for parameter in ('fs.protected_hardlinks', 'fs.protected_symlinks'):
            body = request(policy['server_id'], parameter)
            reading = authenticated(body, agent, broker_pin)
            if (reading['value'] != original[parameter]
                    or reading['value'] != _manual(parameter)):
                raise RuntimeError('Authenticated value does not match procfs')
            print(f'PASS: signed {parameter}={reading["value"]}')
            denied(body, 'replay denied')
        denied(request(policy['server_id'], 'kernel.hostname'),
               'outside allowlist denied')
        denied(request(str(uuid4()), 'fs.protected_hardlinks'),
               'incorrect machine identity denied')
        denied(b'{"purpose":"sg00.sysctl-read-authorization.v1"}',
               'unsigned request denied')
        if any(_manual(name) != value for name, value in original.items()):
            raise RuntimeError('Kernel value changed during read-only acceptance')
        if signed_exchange()['status'] != 'success':
            raise RuntimeError('P1 signed audit regression')
        print('PASS: P1 signed audit preserved')
        print('SG03_SYSCTL_READ_V1=PASS signed=yes replay_denied=yes '
              'readonly=yes broker_receipts=yes')
        return 0
    except (RuntimeError, OSError, ValueError, KeyError, TypeError,
            subprocess.TimeoutExpired) as exc:
        print(f'SG03_SYSCTL_READ_V1=FAIL reason={exc}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
