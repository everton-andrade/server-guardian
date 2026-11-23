"""Host acceptance for M00 signed Lynis installation + live audit on lab VM.

Requires explicit previously granted VM approval. All privileged actions are
executed only through existing root-owned M00 broker and signed Controller.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import os
import json
from pathlib import Path
import secrets
import subprocess
import sys
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'sg-module00-controller-agent-v0.1'))
sys.path.insert(0, str(ROOT / 'tools'))

from p1_lab import AGENT_DOC, signed_exchange, VAGRANT_CONFIG, SSH_KEY, KNOWN_HOSTS
from p2_agent_acceptance import ok, run
from p2_signed_policy import canonical
from sg00.identity import read_public, sign, verify
from sg00_lynis_signed_policy import DOMAIN, PURPOSE
from sg00_lynis_p3d_acceptance import CONTROLLER_STATE
from sg00_lynis_artifact_chunks import verify_assembled
from sg00_lynis_broker_receipts import verify as verify_broker_receipt


def _request(operation: str, server_id: str, execution_id: str | None = None,
             artifact_name: str | None = None, index: int = -1,
             digest: str = "0" * 64, size: int = 0) -> bytes:
    controller = read_public(CONTROLLER_STATE / 'identity.json', 'controller')
    now = datetime.now(timezone.utc)
    unsigned = {
        'schema': 1, 'purpose': PURPOSE,
        'request_id': str(uuid4()), 'controller_id': controller['id'],
        'server_id': server_id, 'execution_id': execution_id or str(uuid4()),
        'operation': operation, 'approved_install': operation == 'package.install.lynis',
        'issued_at': now.isoformat(timespec='microseconds').replace('+00:00', 'Z'),
        'expires_at': (now + timedelta(seconds=120)).isoformat(
            timespec='microseconds').replace('+00:00', 'Z'),
        'nonce': secrets.token_hex(24),
    }
    if artifact_name is not None:
        unsigned.update({'artifact_name': artifact_name, 'chunk_index': index,
                         'expected_sha256': digest, 'expected_size': size})
    return canonical({**unsigned, 'signature': sign(DOMAIN + canonical(unsigned), CONTROLLER_STATE)}) + b'\n'


def _remote(body: bytes, agent: dict[str, str], broker_key: dict[str, str], label: str) -> tuple[dict[str, object], dict[str, object]]:
    request = json.loads(body)
    argv = ['ssh', '-T', '-F', str(VAGRANT_CONFIG.resolve()),
            '-o', 'User=sgagent', '-o', 'IdentitiesOnly=yes',
            '-o', 'IdentityAgent=none', '-i', str(SSH_KEY.resolve()),
            '-o', 'StrictHostKeyChecking=yes',
            '-o', f'UserKnownHostsFile={KNOWN_HOSTS.resolve()}',
            '-o', 'GlobalKnownHostsFile=/dev/null', '-o', 'BatchMode=yes',
            '-o', 'UpdateHostKeys=no', '-o', 'ConnectTimeout=10', 'default']
    duration = (960 if request['operation'] == 'audit.lynis.run' else
                680 if request['operation'] == 'package.install.lynis' else 45)
    response = json.loads(ok(run(argv, body, timeout=duration), label))
    if not isinstance(response, dict):
        raise RuntimeError(f'{label}: invalid Agent receipt')
    original = dict(response)
    signature = original.pop('signature')
    result = original.get('broker_result')
    if (original.get('schema') != 'sg00.lynis-agent-result.v1'
            or original.get('request_id') != request['request_id']
            or original.get('execution_id') != request['execution_id']
            or original.get('server_id') != agent['id']
            or original.get('broker_server_id') != request['server_id']
            or original.get('operation') != request['operation']
            or not isinstance(result, dict)
            or result.get('schema') != 'sg00.lynis-broker-result.v1'
            or result.get('request_id') != request['request_id']
            or result.get('execution_id') != request['execution_id']
            or result.get('server_id') != request['server_id']
            or result.get('controller_id') != request['controller_id']
            or result.get('operation') != request['operation']
            or not isinstance(result.get('result'), dict)
            or not verify(canonical(original), signature, agent)):
        raise RuntimeError(f'{label}: unverified Agent binding')
    if not verify_broker_receipt(result.get('broker_receipt'), request, result['result'], broker_key):
        raise RuntimeError(f'{label}: unverified root broker receipt')
    return result['result'], response


def _save(path: Path, content: bytes) -> None:
    """Exclusive storage for signed receipts and exact Lynis artifact bytes."""
    with path.open('xb') as target:
        os.chmod(target.fileno(), 0o600)
        target.write(content)
        target.flush()
        os.fsync(target.fileno())


def main() -> int:
    try:
        ok(run(['vagrant', 'rsync'], timeout=180), 'Sync vagrant')
        print(ok(run(['vagrant', 'ssh', '-c',
                      'sudo bash /vagrant/provisioning/15-lynis-p3g-install.sh'],
                     timeout=180), 'Install P3G broker route').decode().strip())
        if os.environ.get('SG00_LYNIS_P3H') == '1':
            print(ok(run(['vagrant', 'ssh', '-c',
                          'sudo bash /vagrant/provisioning/16-lynis-p3h-executor.sh'],
                         timeout=180), 'Install P3H isolated executor').decode().strip())
        policy_bytes = ok(run(['vagrant', 'ssh', '-c',
            'sudo cat /var/lib/server-guardian/p2-broker-lab/p2-policy.json'],
            timeout=30), 'Read broker policy')
        server_id = json.loads(policy_bytes)['server_id']
        agent = read_public(AGENT_DOC, 'agent')
        pub_cmd = ('sudo /opt/server-guardian/agent-venv/bin/python '
                   '/opt/server-guardian/p2-broker/p2_attested_gateway.py public')
        broker_key = json.loads(ok(run(['vagrant', 'ssh', '-c', pub_cmd], timeout=30),
                                   'Read broker public key via lab admin'))
        current, _ = _remote(_request('audit.lynis.inspect', server_id), agent, broker_key, 'inspect')
        if current.get('installed') is True and current.get('functional') is True:
            print('PASS: existing Lynis installation functional')
        else:
            installed, _ = _remote(_request('package.install.lynis', server_id), agent, broker_key, 'install')
            if installed.get('status') not in {'installed', 'already_installed'}:
                raise RuntimeError(f'Lynis installation not confirmed: {installed}')
            print('PASS: Lynis installation completed through signed M00 broker')
        current, _ = _remote(_request('audit.lynis.inspect', server_id), agent, broker_key, 'post-install inspect')
        if current.get('installed') is not True or current.get('functional') is not True:
            raise RuntimeError(f'Lynis not functional after installation: {current}')
        audit_req = _request('audit.lynis.run', server_id)
        execution_id = json.loads(audit_req)['execution_id']
        audit, audit_receipt = _remote(audit_req, agent, broker_key, 'audit')
        if audit.get('status') != 'collected' or type(audit.get('hardening_index')) is not int:
            raise RuntimeError(f'Live Lynis audit incomplete: {audit}')
        files = audit.get('artifacts')
        if not isinstance(files, dict) or set(files) != {'lynis.log', 'lynis-report.dat'}:
            raise RuntimeError('Missing original Lynis evidence metadata')
        for meta in files.values():
            if (not isinstance(meta, dict) or type(meta.get('sha256')) is not str or
                    len(meta['sha256']) != 64 or type(meta.get('size')) is not int or
                    meta['size'] <= 0):
                raise RuntimeError('Unverifiable artifact metadata')
        output_dir = CONTROLLER_STATE / 'lynis' / execution_id
        output_dir.mkdir(parents=True, mode=0o700, exist_ok=False)
        output_dir.chmod(0o700)
        _save(output_dir / 'audit-request.json', audit_req.strip())
        _save(output_dir / 'audit-receipt.json', canonical(audit_receipt))
        for filename in ('lynis.log', 'lynis-report.dat'):
            signed, manifest_receipt = _remote(
                _request('audit.lynis.artifact.manifest', server_id, execution_id,
                         artifact_name=filename), agent, broker_key, 'manifest')
            expected = files[filename]
            if (signed.get('execution_id') != execution_id
                    or signed.get('filename') != filename
                    or signed.get('sha256') != expected['sha256']
                    or signed.get('size') != expected['size']):
                raise RuntimeError(f'Artifact manifest mismatch: {filename}')
            blocks = []
            for index in range(signed['chunks']):
                chunk, chunk_receipt = _remote(
                    _request('audit.lynis.artifact.chunk', server_id, execution_id,
                             artifact_name=filename, index=index,
                             digest=signed['sha256'], size=signed['size']),
                    agent, broker_key, 'chunk')
                if (chunk.get('index') != index
                        or chunk.get('expected_sha256') != signed['sha256']
                        or chunk.get('expected_size') != signed['size']):
                    raise RuntimeError('Chunk receipt mismatch')
                blocks.append(chunk)
            payload = verify_assembled(blocks, signed)
            _save(output_dir / filename, payload)
            _save(output_dir / (filename + '.signed-manifest.json'),
                  canonical(manifest_receipt))
            print(f'PASS: transferred {filename} sha256={signed["sha256"]}')
        print(f"PASS: live Lynis audit and artifacts verified index={audit['hardening_index']}")
        print(f'LYNIS_EVIDENCE_DIR={output_dir}')
        if signed_exchange()['status'] != 'success':
            raise RuntimeError('P1 audit regression')
        print('PASS: P1 signed audit preserved')
        print('SG00_LYNIS_P3G_REMOTE=PASS install=yes audit=yes signed_transport=yes broker_receipts=yes')
        return 0
    except (RuntimeError, ValueError, KeyError, TypeError, OSError,
            subprocess.TimeoutExpired) as exc:
        print(f'SG00_LYNIS_P3G_REMOTE=FAIL reason={exc}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
