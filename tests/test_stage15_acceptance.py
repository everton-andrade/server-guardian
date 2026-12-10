"""Acceptance report validation without starting a VM or external services."""
from __future__ import annotations

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import stage15_acceptance as acceptance


def test_unresolved_requires_empty_list() -> None:
    assert acceptance.check_output('unresolved_audits', '{"unresolved": []}')
    assert not acceptance.check_output('unresolved_audits', '{"unresolved": ["x"]}')
    assert not acceptance.check_output('unresolved_audits', 'invalid json')


def test_remote_audit_requires_manifest() -> None:
    valid = {
        'status': 'success', 'evidence_manifest_hash': 'a' * 64,
        'result': {'evidence_manifest': {'signature': 'ed25519'}},
    }
    assert acceptance.check_output('remote_audit', json.dumps(valid))
    valid['evidence_manifest_hash'] = None
    assert not acceptance.check_output('remote_audit', json.dumps(valid))


def test_atomic_report_and_checksum(tmp_path: Path, monkeypatch: object) -> None:
    acceptance.atomic_bytes(tmp_path / 'report.json', b'original')
    assert (tmp_path / 'report.json').read_bytes() == b'original'
    acceptance.atomic_bytes(tmp_path / 'report.json', b'replacement')
    assert (tmp_path / 'report.json').read_bytes() == b'replacement'


def test_verify_report_detects_tampering(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(acceptance, 'REPORT_DIR', tmp_path)
    path, checksum = acceptance.report_paths()
    value = {'schema_version': 1, 'module': '00',
             'result': 'lab_acceptance_passed',
             'production_ready': False, 'checks': []}
    data = json.dumps(value).encode()
    acceptance.atomic_bytes(path, data)
    acceptance.atomic_bytes(checksum,
                            f'{acceptance.digest(data)}  {path.name}\n'.encode())
    assert acceptance.verify_report() == 0
    path.write_bytes(data + b' ')
    assert acceptance.verify_report() == 1
