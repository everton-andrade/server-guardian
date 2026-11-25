"""Non-destructive stage 13/14 acceptance checks, Ubuntu 22.04 lab."""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'sg-module00-controller-agent-v0.1'))
from module_contracts import verify_core_protocols, check_adapter, MODULE_OWNERSHIP  # noqa: E402
from security_boundaries import Principal, authorize, check_agent_unprivileged  # noqa: E402


def check_remote_uid() -> dict[str, int]:
    """Vagrant SSH is only used to inspect numeric credentials, no mutations."""
    result = subprocess.run(
        ['vagrant', 'ssh', '-c', 'id -u; id -ru'],
        cwd=ROOT, capture_output=True, text=True, check=True, timeout=35,
    )
    values = [line.strip() for line in result.stdout.splitlines() if line.strip()]
    if len(values) != 2 or any(not value.isdecimal() for value in values):
        raise ValueError('Unexpected SSH credential inspection output')
    # id -u = effective UID, id -ru = real UID.
    euid, uid = map(int, values)
    check_agent_unprivileged(uid, euid)
    return {'uid': uid, 'euid': euid}


def main() -> int:
    # Deny-before-allow checks never transmit a request to the Agent.
    controller = Principal('test-controller', frozenset({'audit', 'apply'}))
    assert authorize(controller, 'audit', verified_signature=True,
                     replay_fresh=True).allowed
    for operation in ('apply', 'rollback', 'backup', 'update_agent', 'precheck'):
        assert not authorize(controller, operation, verified_signature=True,
                             replay_fresh=True).allowed
    assert not authorize(controller, 'audit', verified_signature=False,
                         replay_fresh=True).allowed
    assert not authorize(controller, 'audit', verified_signature=True,
                         replay_fresh=False).allowed
    assert not authorize(None, 'audit', verified_signature=True,
                         replay_fresh=True).allowed
    print('PASS: unsigned, replayed, unknown and privileged operations denied')

    verify_core_protocols()
    assert check_adapter('transport', object()).missing_methods == ('exchange',)
    assert set(MODULE_OWNERSHIP) == {f'{n:02d}' for n in range(1, 8)}
    print('PASS: published integration interfaces unchanged; missing adapter denied')
    creds = check_remote_uid()
    print(f"PASS: Ubuntu lab SSH session is unprivileged (uid={creds['uid']}, euid={creds['euid']})")
    print('INFO: inspect of SSH identity is NOT proof of a dedicated production Agent account')
    print('PASS: stages 13/14 boundaries checked; no sudo or hardening')
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError, ValueError, PermissionError, subprocess.SubprocessError,
            AssertionError) as exc:
        print(f'FAIL: {type(exc).__name__}: {exc}', file=sys.stderr)
        raise SystemExit(1)
