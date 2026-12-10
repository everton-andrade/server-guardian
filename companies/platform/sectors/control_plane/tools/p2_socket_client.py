"""Unprivileged P2 lab client; transports an opaque Controller-signed envelope."""
from __future__ import annotations

import argparse
import json
import socket
import sys

SOCKET_PATH = '/run/server-guardian/p2-broker.sock'
MAX_SIZE = 4096


def exchange(payload: bytes, *, path: str = SOCKET_PATH) -> dict[str, object]:
    if not payload or len(payload) > MAX_SIZE or b'\n' in payload:
        raise ValueError('Invalid signed request size or framing')
    # Only named Lynis operations may hold the socket beyond P2's short timeout.
    try:
        request = json.loads(payload)
        operation = request.get('operation') if type(request) is dict else None
        purpose = request.get('purpose') if type(request) is dict else None
    except (ValueError, UnicodeError):
        operation, purpose = None, None
    timeout = 10.0
    if purpose == 'sg00.lynis-authorization.v1':
        if operation == 'package.install.lynis':
            timeout = 660.0
        elif operation == 'audit.lynis.run':
            timeout = 950.0
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as conn:
        conn.settimeout(timeout)
        conn.connect(path)
        conn.sendall(payload + b'\n')
        result = bytearray()
        while b'\n' not in result and len(result) <= 8192:
            part = conn.recv(1024)
            if not part:
                raise ValueError('Incomplete socket response')
            result.extend(part)
    content, separator, trailing = result.partition(b'\n')
    if not separator or trailing or len(content) > 8192:
        raise ValueError('Malformed socket response')
    data = json.loads(content)
    if not isinstance(data, dict):
        raise ValueError('Invalid response type')
    return data


def main() -> int:
    argparse.ArgumentParser().parse_args()
    try:
        payload = sys.stdin.buffer.read(MAX_SIZE + 1).strip()
        response = exchange(payload)
        print(json.dumps(response, sort_keys=True))
        return 0 if response.get('status') != 'rejected' else 2
    except (OSError, ValueError, TimeoutError) as exc:
        print(f'ERROR: socket request failed ({type(exc).__name__})', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
