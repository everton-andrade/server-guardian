"""Stage 8 acceptance: check two consecutive signed manifests via real SSH."""
from __future__ import annotations

import json
import sys
from pathlib import Path

from sg00.controller import exchange
from sg00.identity import read_public
from sg00.evidence_chain import GENESIS, check, digest, ManifestError

ROOT = Path(__file__).resolve().parent.parent
PUBLIC = ROOT / 'sg-module00-controller-agent-v0.1' / 'bootstrap'
STATE = Path.home() / '.local/state/sg00-controller-lab-v03'


def main() -> int:
    agent = read_public(PUBLIC / 'agent-public.json', 'agent')
    responses = [exchange(PUBLIC / 'ssh_config', PUBLIC / 'known_hosts',
                          STATE, agent) for _ in range(2)]
    older, newer = (r['result']['evidence_manifest'] for r in responses)
    for response in responses:
        manifest = response['result']['evidence_manifest']
        check(manifest, response['evidence_manifest_hash'],
              response['result']['inventory'], response['request_id'],
              response['server_id'], agent)
    print('PASS: two live SSH responses contain valid Ed25519 signed manifests')
    if newer['sequence'] != older['sequence'] + 1:
        raise ManifestError('Nonconsecutive audit sequence; concurrent audit?')
    if newer['previous_hash'] != responses[0]['evidence_manifest_hash']:
        raise ManifestError('Manifest chain link mismatch')
    print('PASS: consecutive manifest hashes form a valid chain')
    forged = dict(newer, inventory_sha256='f' * 64)
    try:
        check(forged, responses[1]['evidence_manifest_hash'],
              responses[1]['result']['inventory'], responses[1]['request_id'],
              responses[1]['server_id'], agent)
    except ManifestError:
        print('PASS: tampered evidence manifest rejected')
    else:
        raise ManifestError('Tampered manifest was accepted')
    output_dir = STATE / 'acceptance-evidence'
    output_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    output_dir.chmod(0o700)
    path = output_dir / f"stage8-{responses[1]['request_id']}.json"
    with path.open('x', encoding='utf-8') as stream:
        stream.write(json.dumps(responses, indent=2, sort_keys=True) + '\n')
    path.chmod(0o600)
    print(f'PASS: verified chain evidence saved: {path}')
    print('PASS: Stage 8 finished; no hardening applied')
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (ManifestError, OSError, ValueError) as error:
        print(f'FAIL: {error}', file=sys.stderr)
        raise SystemExit(2)
