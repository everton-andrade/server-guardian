"""Stage 9/10: audit the existing Ubuntu VM through a host-side target registry."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from orchestrator import Journal, run

ROOT = Path(__file__).resolve().parent.parent
STATE = Path.home() / '.local/state/sg00-controller-lab-v03'
PUBLIC = ROOT / 'sg-module00-controller-agent-v0.1' / 'bootstrap'
REGISTRY = STATE / 'targets-stage9.json'
LEDGER = STATE / 'orchestration.sqlite3'


def provision_registry() -> None:
    """Create only once; never overwrite user-maintained registry."""
    if REGISTRY.exists():
        return
    identity = json.loads((PUBLIC / 'agent-public.json').read_text(encoding='utf-8'))
    REGISTRY.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    REGISTRY.parent.chmod(0o700)
    item = {
        'name': 'ubuntu-2204',
        'server_id': identity['id'],
        'ssh_config': str(PUBLIC / 'ssh_config'),
        'known_hosts': str(PUBLIC / 'known_hosts'),
        'controller_state': str(STATE),
        'agent_public': str(PUBLIC / 'agent-public.json'),
    }
    # Exclusive create; no silent overwrite.
    with REGISTRY.open('x', encoding='utf-8') as file:
        json.dump({'schema_version': 1, 'targets': [item]}, file, indent=2)
        file.write('\n')
    REGISTRY.chmod(0o600)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('--unresolved', action='store_true')
    args = parser.parse_args()
    if args.unresolved:
        print(json.dumps({'unresolved': Journal(LEDGER).unresolved()}, indent=2))
        return 0
    provision_registry()
    result = run(REGISTRY, LEDGER, workers=2)
    print(json.dumps(result, indent=2))
    statuses = [row['status'] for row in result['results']]
    if all(status == 'success' for status in statuses):
        print('PASS: signed read-only orchestration with persistent execution states')
        return 0
    print('FAIL: at least one target did not return verified success', file=sys.stderr)
    return 2


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError, ValueError) as error:
        print(f'ERROR: {type(error).__name__}', file=sys.stderr)
        raise SystemExit(2)
