"""Acceptance evidence must survive transport and reject forged completeness."""
import json
from pathlib import Path
import shutil

import pytest

from lab.native_modes_report import sha, verify
from sg00_sysctl_policy import Denied

DATA = Path(__file__).resolve().parents[1] / 'docs/qualifications/debian13-cli-20261129'


def test_retained_native_mode_evidence():
    result = verify(DATA)
    assert result['modes'] == 3
    assert result['control_mode_pairs'] == 15
    assert result['broker_receipts'] >= 105
    assert result['agent_responses'] >= 30
    assert result['mode_api_reports'] == 30


@pytest.mark.parametrize('mutation', ['signature', 'removed_control'])
def test_recomputed_hashes_do_not_hide_forgery(tmp_path, mutation):
    copy = tmp_path / 'evidence'
    shutil.copytree(DATA, copy)
    target = next((copy / 'evidence/modes/completo/persistence').glob('*.json'))
    if mutation == 'signature':
        value = json.loads(target.read_text())
        signature = value['applied']['signature']
        value['applied']['signature'] = ('A' if signature[0] != 'A' else 'B') + signature[1:]
        target.write_text(json.dumps(value))
        error, message = Denied, 'Invalid broker receipt signature'
    else:
        target.unlink()
        error, message = ValueError, 'Control matrix incomplete'
    hashes = {str(p.relative_to(copy)): sha(p) for p in copy.rglob('*')
              if p.is_file() and p.name != 'files.json'}
    (copy / 'files.json').write_text(json.dumps(hashes))
    with pytest.raises(error, match=message):
        verify(copy)
