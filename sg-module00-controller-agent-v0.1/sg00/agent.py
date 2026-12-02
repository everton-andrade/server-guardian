"""One-shot agent: reads one JSON request, writes one signed response."""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from .security import MAX_REQUEST_BYTES, RejectedRequest, process


def main() -> int:
    parser = argparse.ArgumentParser(description='Read-only Server Guardian agent')
    parser.add_argument('--state', default=Path.home() / '.local/state/server-guardian-agent', type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    try:
        if (args.state / 'security-events.enabled').is_file():
            os.environ['SG_SECURITY_EVENTS_STATE'] = str(args.state / 'security-events')
        else:
            os.environ.pop('SG_SECURITY_EVENTS_STATE', None)
        request = sys.stdin.buffer.read(MAX_REQUEST_BYTES + 1)
        reply = process(args.state, request)
        sys.stdout.buffer.write(reply + b'\n')
        sys.stdout.buffer.flush()
        return 0
    except (RejectedRequest, ValueError, OSError) as error:
        # Never return request contents, tracebacks, or key material.
        if isinstance(error, RejectedRequest):
            print(f'Agent rejected request: {error}', file=sys.stderr)
        else:
            print('Agent unavailable or misconfigured', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
