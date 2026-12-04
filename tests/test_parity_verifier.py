import hashlib
import json
import zipfile
import pytest
from lab.verify_parity import source_identity


def artifact(path, corrupt=False, escape=False, duplicate=False):
    files={'release/product.json':json.dumps(dict(schema='sg.product.v1',version='test',state_contract='sg00-state-v1')).encode(),'guardian.py':b'print(1)\n'}
    if escape:files['../../outside']=b'outside'
    manifest=dict(files={name:hashlib.sha256(body).hexdigest() for name,body in files.items()},schema_version=1,state_contract='sg00-state-v1')
    with zipfile.ZipFile(path,'w') as archive:
        for name,body in files.items():archive.writestr('server-guardian/'+name,b'changed' if corrupt and name=='guardian.py' else body)
        for _ in range(2 if duplicate else 1):archive.writestr('server-guardian/release-manifest.json',json.dumps(manifest))


def test_verifier_rejects_tampered_code_in_an_otherwise_valid_source(tmp_path):
    p=tmp_path/'source.zip';artifact(p)
    product,_=source_identity(p);assert product['runtime_files']==2
    artifact(p,corrupt=True)
    with pytest.raises(AssertionError):source_identity(p)


def test_verifier_rejects_manifest_path_escape(tmp_path):
    p=tmp_path/'source.zip';artifact(p,escape=True)
    with pytest.raises(AssertionError):source_identity(p)
    assert not (tmp_path.parent/'outside').exists()


def test_verifier_rejects_ambiguous_duplicate_manifest(tmp_path):
    p=tmp_path/'source.zip'
    with pytest.warns(UserWarning):artifact(p,duplicate=True)
    with pytest.raises(AssertionError):source_identity(p)
