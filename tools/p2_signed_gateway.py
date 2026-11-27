"""Root-only P2 signed authorization gateway; fixed fixture operations only."""
from __future__ import annotations

import json
from pathlib import Path
import sys

from p2_privileged_broker import STATE, execute
from p2_signed_policy import Denied, MAX_SIZE, authorize


def main() -> int:
    try:
        request = authorize(sys.stdin.buffer.read(MAX_SIZE + 1), STATE)
        result = execute(request['action'], txid=request['txid'],
                         payload=request['payload'], root=STATE)
    except (Denied, ValueError, OSError) as exc:
        print(f'ERROR: P2 signed request rejected ({type(exc).__name__})',
              file=sys.stderr)
        return 2
    print(json.dumps({'request_id': request['request_id'], 'result': result},
                     sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
