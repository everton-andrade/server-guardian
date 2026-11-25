"""Negative and positive tests for safely correlating declared scope."""

import copy

import pytest

from modules.module_02.change_correlation import correlate, validate_declaration
from modules.module_02.client_evidence import build_report
from modules.module_02.snapshot import collect_manifest


def inputs(tmp_path):
    root = tmp_path / 'target'
    root.mkdir()
    (root / 'file').write_text('old')
    before = collect_manifest(root)
    (root / 'file').write_text('new')
    after = collect_manifest(root)
    return before, after, build_report(before, after)


def declaration(paths=None):
    return {'schema_version': 'sg02-expected-changes-1',
            'expected_changes': {'created': [], 'removed': [],
                                 'modified': paths if paths is not None else []}}


def test_matching_declared_change_is_not_authorized(tmp_path):
    before, after, evidence = inputs(tmp_path)
    output = correlate(evidence, before, after, declaration(['file']))
    assert output['status'] == 'DRIFT'
    assert output['matches_declaration_not_authorization']['modified'] == ['file']
    assert output['authorization_verified'] is False
    assert output['signed_sg02_evidence'] is False


def test_undeclared_change(tmp_path):
    before, after, evidence = inputs(tmp_path)
    output = correlate(evidence, before, after, declaration())
    assert output['undeclared_observed']['modified'] == ['file']


def test_tampering_rejected(tmp_path):
    before, after, evidence = inputs(tmp_path)
    evidence['comparison']['counts']['modified'] = 0
    with pytest.raises(ValueError):
        correlate(evidence, before, after, declaration())


@pytest.mark.parametrize('path', ['/etc/passwd', '../escape', 'a/../b',
                                  'a//b', 'a\\b', 'a\nname', '', './a'])
def test_bad_paths(path):
    with pytest.raises(ValueError):
        validate_declaration(declaration([path]))


def test_missing_category_and_duplicates():
    bad = declaration(['file', 'file'])
    with pytest.raises(ValueError):
        validate_declaration(bad)
    bad = declaration()
    del bad['expected_changes']['created']
    with pytest.raises(ValueError):
        validate_declaration(bad)


def test_incomplete_stays_partial(tmp_path):
    before, after, _ = inputs(tmp_path)
    before['complete'] = False
    evidence = build_report(before, after)
    result = correlate(evidence, before, after, declaration())
    assert result['status'] == 'PARTIAL'


def test_invalid_context_rejected(tmp_path):
    before, after, evidence = inputs(tmp_path)
    with pytest.raises(ValueError):
        correlate(evidence, before, after, declaration(), {'verified_module00_audit': True})
