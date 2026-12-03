import hashlib
import json
from uuid import uuid4
from acceptance_matrix import gate, verify_evidence
from release_identity import ROOT, identity


def test_empty_directory_is_not_qualification(tmp_path):
    result=gate(tmp_path)
    assert not result['ready'] and len(result['profiles'])==4
    assert 'fleet:missing_or_invalid_report' in result['missing']


def test_all_four_profiles_require_same_runtime_and_native_evidence(tmp_path):
    policy=json.loads((ROOT/'release/acceptance-policy.json').read_text()); product=identity()
    p=tmp_path/'evidence.json';p.write_text('{}')
    record=dict(status='passed',evidence=p.name,sha256=hashlib.sha256(p.read_bytes()).hexdigest())
    for name,platform in policy['profiles'].items():
        report=dict(schema='sg.acceptance.result.v1',profile=name,native=True,status='passed',
                    runtime_sha256=product['runtime_sha256'],product_version=product['version'],
                    os_id=platform['os_id'],version_id=platform['version_id'],roles=policy['roles'],controls=policy['controls'],
                    boot_ids=[str(uuid4()) for _ in range(3)],
                    checks={key:record for key in policy['common_checks']+policy['desktop_checks']})
        (tmp_path/(name+'.json')).write_text(json.dumps(report))
    fleet=dict(runtime_sha256=product['runtime_sha256'],native=True,status='passed',machine_ids=['a','b'],checks={key:record for key in policy['fleet_checks']})
    (tmp_path/'fleet.json').write_text(json.dumps(fleet))
    assert gate(tmp_path)['ready']  # Synthetic gate fixture, not native qualification.
    path=tmp_path/'debian13-cli.json';d=json.loads(path.read_text());d['runtime_sha256']='0'*64;path.write_text(json.dumps(d))
    assert not gate(tmp_path)['ready']
    p.write_text('changed')
    assert not gate(tmp_path)['profiles']['ubuntu2404-server']['ready']


def test_evidence_cannot_escape_directory(tmp_path):
    assert not verify_evidence(tmp_path,dict(status='passed',evidence='../secret',sha256='a'*64))
