"""Unprivileged, read-only APT preflight diagnostics for P3G. No installation."""
from __future__ import annotations

import json
import sys

from sg00_lynis_apt_install import (
    InstallRejected,
    _packages,
    _successful,
    command,
    preflight,
)
from sg00_lynis_inspection import inspect_lynis
from sg00_lynis_provenance import ProvenanceDenied, verify_candidate

SIMULATE = (
    '/usr/bin/apt-get', '-s', '--no-install-recommends', '--no-remove',
    '--no-upgrade', 'install', '--', 'lynis',
)


def main() -> int:
    try:
        inspection = inspect_lynis()
        print('SG00_LYNIS_DIAG_INSPECT=' + json.dumps({
            key: inspection.get(key)
            for key in ('distribution', 'version', 'installed', 'functional',
                        'package_version', 'lynis_version')
        }, sort_keys=True), flush=True)
        simulation = command(SIMULATE, 40)
        print('SG00_LYNIS_DIAG_SIMULATE=' + json.dumps({
            'code': simulation.code, 'timed_out': simulation.timed_out,
            'error': simulation.error,
            'output_tail': simulation.output[-2000:],
        }, sort_keys=True), flush=True)
        if simulation.code != 0 or simulation.timed_out or simulation.error:
            print('SG00_LYNIS_DIAG=BLOCKED step=apt_simulation', flush=True)
            return 2
        packages = _packages(_successful(simulation, 'APT simulation'))
        print('SG00_LYNIS_DIAG_PACKAGES=' + json.dumps(packages), flush=True)
        global_policy = command(('/usr/bin/apt-cache', 'policy'), 10)
        if global_policy.code != 0 or global_policy.error:
            print('SG00_LYNIS_DIAG=BLOCKED step=global_policy', flush=True)
            return 2
        for package in packages:
            policy = command(('/usr/bin/apt-cache', 'policy', package), 10)
            try:
                candidate = verify_candidate(policy.output, inspection['distribution'],
                                             {'22.04': 'jammy', '24.04': 'noble',
                                              '12': 'bookworm', '13': 'trixie'}.get(
                                                  inspection['version'], 'unsupported'),
                                             global_policy=global_policy.output)
            except (ProvenanceDenied, ValueError) as exc:
                print('SG00_LYNIS_DIAG_POLICY=' + json.dumps({
                    'package': package, 'code': policy.code,
                    'error': type(exc).__name__, 'detail': str(exc),
                    'policy_tail': policy.output[-2000:],
                }, sort_keys=True), flush=True)
                print('SG00_LYNIS_DIAG=BLOCKED step=apt_provenance', flush=True)
                return 2
            print('SG00_LYNIS_DIAG_CANDIDATE=' + json.dumps({
                'package': package, 'version': candidate.version,
                'source_url': candidate.source_url, 'suite': candidate.suite,
            }, sort_keys=True), flush=True)
        result = preflight()
        print('SG00_LYNIS_DIAG=PASS preflight=allowed no_install=yes '
              'packages=' + str(len(result['packages'])), flush=True)
        return 0
    except (InstallRejected, ProvenanceDenied, ValueError, KeyError,
            OSError, TypeError) as exc:
        print('SG00_LYNIS_DIAG=BLOCKED reason=' + type(exc).__name__ +
              ' detail=' + repr(str(exc)), flush=True)
        return 2


if __name__ == '__main__':
    sys.exit(main())
