"""SG02 Controller-side restricted SSH signing client (no private Agent keys)."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'sg-module00-controller-agent-v0.1'))
from sg00.identity import read_public
from sg00.sg02_bridge import canonical, make_request, verify_evidence
from p1_lab import AGENT_DOC, CONTROLLER_STATE, KNOWN_HOSTS, SSH_KEY, VAGRANT_CONFIG


class SG02RemoteError(RuntimeError):
    """Fail closed on remote, signature or data errors."""


def remote_request(request: dict) -> subprocess.CompletedProcess[bytes]:
    """Send only a signed SG02 payload through the pinned forced-command SSH."""
    args = [
        'ssh', '-T', '-F', str(VAGRANT_CONFIG.resolve()),
        '-o', 'User=sgagent', '-o', 'IdentitiesOnly=yes',
        '-o', 'IdentityAgent=none', '-i', str(SSH_KEY.resolve()),
        '-o', 'StrictHostKeyChecking=yes',
        '-o', f'UserKnownHostsFile={KNOWN_HOSTS.resolve()}',
        '-o', 'GlobalKnownHostsFile=/dev/null', '-o', 'BatchMode=yes',
        '-o', 'UpdateHostKeys=no', '-o', 'ConnectTimeout=10', 'default',
    ]
    try:
        return subprocess.run(args, input=canonical(request) + b'\n',
                              capture_output=True, timeout=40, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise SG02RemoteError('SSH unavailable or timed out') from exc


def expected_fields(request: dict) -> dict[str, str]:
    return {name: request[name] for name in (
        'server_id', 'execution_id', 'manifest_sha256', 'before_sha256',
        'after_sha256', 'comparison_sha256')}


def sign_remote(execution_id: str, manifest_sha256: str, before_sha256: str,
                after_sha256: str, comparison_sha256: str) -> dict:
    """Return the Agent-signed bundle only after independent local verification."""
    agent = read_public(AGENT_DOC, 'agent')
    request = make_request(CONTROLLER_STATE, agent['id'], execution_id,
                           manifest_sha256, before_sha256, after_sha256,
                           comparison_sha256)
    result = remote_request(request)
    if result.returncode != 0 or len(result.stdout) > 65536:
        raise SG02RemoteError('Agent rejected request or response oversized')
    try:
        bundle = json.loads(result.stdout)
    except (TypeError, ValueError) as exc:
        raise SG02RemoteError('Invalid Agent response') from exc
    if (not isinstance(bundle, dict) or not isinstance(bundle.get('record'), dict)
            or bundle['record'].get('request_id') != request['request_id']
            or bundle['record']['controller_id'] != request['controller_id']
            or not verify_evidence(bundle, agent, expected_fields(request))):
        raise SG02RemoteError('Untrusted or mismatched SG02 signed evidence')
    return bundle


def output_new(path: Path, bundle: dict) -> None:
    """Never overwrite an existing artifact or follow symlinks."""
    content = canonical(bundle) + b'\n'
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
    except BaseException:
        path.unlink(missing_ok=True)
        raise


def main() -> int:
    parser = argparse.ArgumentParser(description='M00 SG02 signed remote evidence API')
    parser.add_argument('--execution-id', required=True)
    parser.add_argument('--manifest-sha256', required=True)
    parser.add_argument('--before-sha256', required=True)
    parser.add_argument('--after-sha256', required=True)
    parser.add_argument('--comparison-sha256', required=True)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    try:
        bundle = sign_remote(args.execution_id, args.manifest_sha256,
                             args.before_sha256, args.after_sha256,
                             args.comparison_sha256)
        output_new(args.output, bundle)
        print('SG00_SG02_REMOTE=PASS signed=yes authorization_verified=no '
              f"sequence={bundle['record']['sequence']}")
        return 0
    except (SG02RemoteError, OSError, ValueError, KeyError, TypeError) as exc:
        print(f'SG00_SG02_REMOTE=FAIL reason={type(exc).__name__}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
