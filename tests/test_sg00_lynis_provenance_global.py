"""Realistic Ubuntu apt-cache split-output provenance checks."""
from unittest.mock import patch

import pytest

from sg00_lynis_apt_install import CommandResult, InstallRejected, preflight
from sg00_lynis_provenance import ProvenanceDenied, verify_candidate

PACKAGE = '''lynis:
  Installed: (none)
  Candidate: 3.0.7-1
  Version table:
     3.0.7-1 500
        500 https://mirrors.edge.kernel.org/ubuntu jammy/universe amd64 Packages
'''
GLOBAL = '''Package files:
 100 /var/lib/dpkg/status
     release a=now
 500 https://mirrors.edge.kernel.org/ubuntu jammy/universe amd64 Packages
     release v=22.04,o=Ubuntu,a=jammy,n=jammy,l=Ubuntu,c=universe,b=amd64
     origin mirrors.edge.kernel.org
Pinned packages:
'''


def test_split_apt_policy_allowed() -> None:
    result = verify_candidate(PACKAGE, 'ubuntu', 'jammy', GLOBAL)
    assert result.version == '3.0.7-1'


def test_missing_global_metadata_rejected() -> None:
    with pytest.raises(ProvenanceDenied):
        verify_candidate(PACKAGE, 'ubuntu', 'jammy', '')


def test_wrong_origin_rejected() -> None:
    with pytest.raises(ProvenanceDenied):
        verify_candidate(PACKAGE, 'ubuntu', 'jammy', GLOBAL.replace('o=Ubuntu', 'o=Other'))


def test_wrong_codename_rejected() -> None:
    with pytest.raises(ProvenanceDenied):
        verify_candidate(PACKAGE, 'ubuntu', 'noble', GLOBAL)


def test_host_spoof_rejected() -> None:
    with pytest.raises(ProvenanceDenied):
        verify_candidate(PACKAGE.replace('kernel.org', 'kernel.org.example'), 'ubuntu', 'jammy', GLOBAL.replace('kernel.org', 'kernel.org.example'))


def test_mismatched_package_and_global_sources_rejected() -> None:
    with pytest.raises(ProvenanceDenied):
        verify_candidate(PACKAGE, 'ubuntu', 'jammy', GLOBAL.replace('https://', 'http://'))


def test_duplicate_global_index_rejected() -> None:
    with pytest.raises(ProvenanceDenied):
        verify_candidate(PACKAGE, 'ubuntu', 'jammy', GLOBAL + GLOBAL)


def test_full_preflight() -> None:
    def run(argv: tuple[str, ...], _timeout: int) -> CommandResult:
        if argv[0].endswith('apt-get'):
            return CommandResult(0, 'Inst lynis (3.0.7-1 Ubuntu:22.04/jammy [all])\n')
        if len(argv) == 2:
            return CommandResult(0, GLOBAL)
        return CommandResult(0, PACKAGE)
    with patch('sg00_lynis_apt_install.os_release', return_value={'distribution': 'ubuntu', 'version': '22.04'}):
        assert preflight(run)['versions']['lynis'] == '3.0.7-1'


def test_embedded_global_conflict_rejected() -> None:
    package = PACKAGE + '            release v=22.04,o=Other,a=jammy,n=jammy,l=Other,c=universe,b=amd64\n'
    with pytest.raises(ProvenanceDenied):
        verify_candidate(package, 'ubuntu', 'jammy', GLOBAL)
