"""Root-owned, systemd socket-activated bridge to the fixed P2 lab broker.

Security boundary: SO_PEERCRED + independently verified Ed25519 authorization.
The broker never takes a filesystem path or command from a caller.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import pwd
import socket
import stat
import struct
import sys

from p2_privileged_broker import STATE, execute
from p2_execution_receipts import execute_attested
from p2_signed_policy import Denied, MAX_SIZE, authorize
from sg00_lynis_runtime import evaluate_lynis
from sg00_sysctl_runtime import evaluate_sysctl
from sg00_sysctl_envelope import PURPOSE as SYSCTL_PURPOSE
from sg00_sysctl_read import SysctlReadDenied
from sg00_lynis_backend import LynisBackendError
from sg00_lynis_apt_install import InstallRejected
from sg00_lynis_artifact_chunks import ArtifactDenied
from sg00_lynis_signed_policy import PURPOSE as LYNIS_PURPOSE

MAX_RESPONSE = 8192


def peer_uid(connection: socket.socket) -> int:
    """Ask Linux for the kernel-authenticated peer identity."""
    data = connection.getsockopt(
        socket.SOL_SOCKET, socket.SO_PEERCRED, struct.calcsize('3i')
    )
    _pid, uid, _gid = struct.unpack('3i', data)
    return uid


def read_request(connection: socket.socket) -> bytes:
    """Read exactly one newline-delimited, bounded JSON document."""
    connection.settimeout(8.0)
    chunks = bytearray()
    while len(chunks) <= MAX_SIZE:
        packet = connection.recv(min(1024, MAX_SIZE + 2 - len(chunks)))
        if not packet:
            raise Denied('Incomplete frame')
        chunks.extend(packet)
        if b'\n' in packet:
            message, separator, remainder = chunks.partition(b'\n')
            if not separator or remainder or not message:
                raise Denied('Invalid frame')
            return bytes(message)
    raise Denied('Oversized frame')


def evaluate(body: bytes, uid: int, *, allowed_uid: int) -> dict[str, object]:
    """Never authorize solely on Unix user identity."""
    if uid != allowed_uid or allowed_uid == 0:
        raise Denied('Forbidden peer')
    # Parse the signed action without consuming its nonce twice.
    # execute_attested performs the full authorization inside root broker.
    envelope = json.loads(body)
    if isinstance(envelope, dict) and envelope.get('purpose') == SYSCTL_PURPOSE:
        return evaluate_sysctl(body)
    if isinstance(envelope, dict) and envelope.get('purpose') == LYNIS_PURPOSE:
        return evaluate_lynis(body)
    if isinstance(envelope, dict) and envelope.get('action') == 'apply':
        # Authorization + execution + attestation are one root-only path.
        # Never authorize twice: the signed request nonce is single-use.
        return execute_attested(body)
    request = authorize(body, STATE)
    result = execute(
        request['action'], txid=request['txid'],
        payload=request['payload'], root=STATE
    )
    return {'request_id': request['request_id'], 'result': result}


def handle(connection: socket.socket, allowed_uid: int) -> None:
    """Fail closed and never leak stack traces or policy contents to clients."""
    try:
        uid = peer_uid(connection)
        if uid != allowed_uid:
            raise Denied('Forbidden peer')
        request = read_request(connection)
        response = evaluate(request, uid, allowed_uid=allowed_uid)
        payload = json.dumps(response, sort_keys=True).encode() + b'\n'
        if len(payload) > MAX_RESPONSE:
            raise Denied('Response too large')
    except (Denied, ValueError, OSError, UnicodeError, KeyError, TypeError, LynisBackendError, InstallRejected, ArtifactDenied, SysctlReadDenied) as exc:
        payload = json.dumps({
            'status': 'rejected', 'error': type(exc).__name__
        }, sort_keys=True).encode() + b'\n'
    connection.sendall(payload)


def inherited_socket() -> socket.socket:
    """Consume the one socket activated by systemd, never bind a caller path."""
    if os.geteuid() != 0:
        raise RuntimeError('Broker must run as root')
    if os.environ.get('LISTEN_PID') != str(os.getpid()):
        raise RuntimeError('Socket activation PID mismatch')
    if os.environ.get('LISTEN_FDS') != '1':
        raise RuntimeError('Expected exactly one socket')
    listener = socket.socket(fileno=3)
    if listener.family != socket.AF_UNIX or listener.type != socket.SOCK_STREAM:
        raise RuntimeError('Invalid activated socket')
    state = STATE.lstat()
    if not stat.S_ISDIR(state.st_mode) or state.st_uid != 0:
        raise RuntimeError('Unsafe broker state')
    return listener


def serve() -> None:
    allowed_uid = pwd.getpwnam('sgagent').pw_uid
    listener = inherited_socket()
    while True:
        connection, _ = listener.accept()
        with connection:
            try:
                handle(connection, allowed_uid)
            except (OSError, TimeoutError):
                continue


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('--serve', action='store_true', required=True)
    parser.parse_args()
    try:
        serve()
    except (RuntimeError, OSError, KeyError) as exc:
        print(f'P2 socket bridge failed: {type(exc).__name__}', file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
