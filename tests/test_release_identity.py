import json
from release_identity import identity


def test_runtime_identity_ignores_documentation_and_detects_code_changes(tmp_path):
    (tmp_path / 'release').mkdir()
    (tmp_path / 'release/product.json').write_text(json.dumps(dict(
        schema='sg.product.v1', version='test', state_contract='sg00-state-v1')))
    (tmp_path / 'tools').mkdir()
    p = tmp_path / 'tools/example.py'
    p.write_text('x=1\n')
    first = identity(tmp_path)
    (tmp_path / 'README.md').write_text('Different documentation')
    assert identity(tmp_path) == first
    generated = tmp_path / 'tools/build/generated.py'
    generated.parent.mkdir()
    generated.write_text('packaging output')
    assert identity(tmp_path) == first
    p.write_text('x=2\n')
    assert identity(tmp_path)['runtime_sha256'] != first['runtime_sha256']


def test_real_identity_has_preserved_contracts():
    result = identity()
    assert result['state_contract'] == 'sg00-state-v1'
    assert result['authorization_contract'] == 'sg.controls.runtime.v1'
    assert result['runtime_files'] > 100
