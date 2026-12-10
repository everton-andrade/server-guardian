import hashlib
import json
import subprocess
from pathlib import Path
import pytest
from companies.labs import replica_plan,prepare_replica


def profile():
    return dict(schema='sg.lab.profile.v1',os=dict(id='debian',version='13',architecture='amd64',kernel='6.12.1'),role='application',packages=[dict(name='nginx',version='1.26.3')],services=[dict(name='nginx.service',expected_state='active')])


def test_profile_cannot_execute_or_copy_identity_without_approval():
    with pytest.raises(ValueError):replica_plan(profile())
    plan=replica_plan(profile(),approved_packages=['nginx'],approved_services=['nginx.service'])
    assert plan['booted'] is False and plan['health']=='not_verified'
    assert 'production_agent_identity' in plan['excludes']
    bad=profile();bad['password']='secret'
    with pytest.raises(ValueError):replica_plan(bad,approved_packages=['nginx'],approved_services=['nginx.service'])
    bad=profile();bad['packages'].append(bad['packages'][0])
    with pytest.raises(ValueError):replica_plan(bad,approved_packages=['nginx'],approved_services=['nginx.service'])


def test_unsupported_system_does_not_claim_compatible():
    bad=profile();bad['os']['id']='ubuntu'
    with pytest.raises(ValueError):replica_plan(bad,approved_packages=['nginx'],approved_services=['nginx.service'])


def test_prepare_records_failure_without_overwrite_or_base_mutation(tmp_path,monkeypatch):
    from companies.labs.sectors.replicas import builder
    base=tmp_path/'clean.qcow2';base.write_bytes(b'fake-approved-format-for-unit-test-only');before=hashlib.sha256(base.read_bytes()).hexdigest()
    monkeypatch.setattr(subprocess,'check_output',lambda *a,**kw:b'{"format":"qcow2"}')
    monkeypatch.setattr(subprocess,'run',lambda *a,**kw:(_ for _ in ()).throw(subprocess.CalledProcessError(1,a)))
    with pytest.raises(subprocess.CalledProcessError):prepare_replica(profile(),base,before,tmp_path/'replica',approved_packages=['nginx'],approved_services=['nginx.service'])
    assert json.loads((tmp_path/'replica/replica.json').read_text())['status']=='failed_prepare'
    assert hashlib.sha256(base.read_bytes()).hexdigest()==before
    with pytest.raises(FileExistsError):prepare_replica(profile(),base,before,tmp_path/'replica',approved_packages=['nginx'],approved_services=['nginx.service'])


def test_wrong_hash_rejects_before_any_qemu_or_output(tmp_path,monkeypatch):
    base=tmp_path/'base';base.write_bytes(b'test')
    monkeypatch.setattr(subprocess,'check_output',lambda *a,**kw:pytest.fail('Never inspect unapproved base'))
    with pytest.raises(ValueError):prepare_replica(profile(),base,'0'*64,tmp_path/'output',approved_packages=['nginx'],approved_services=['nginx.service'])
    assert not (tmp_path/'output').exists()


def test_prepared_seed_has_new_instance_no_customer_keys_no_shell(tmp_path,monkeypatch):
    base=tmp_path/'base';base.write_bytes(b'not-an-os-unit-fixture');before=hashlib.sha256(base.read_bytes()).hexdigest()
    monkeypatch.setattr(subprocess,'check_output',lambda *a,**kw:b'{"format":"qcow2"}')
    calls=[]
    def run(args,**kwargs):
        calls.append(args)
        if args[0]=='qemu-img':Path(args[-1]).write_bytes(b'overlay-fixture')
        else:Path(args[args.index('-output')+1]).write_bytes(b'seed-fixture')
    monkeypatch.setattr(subprocess,'run',run)
    ids=[]
    for name in ['one','two']:
        result=prepare_replica(profile(),base,before,tmp_path/name,approved_packages=['nginx'],approved_services=['nginx.service']);ids.append(result['instance_id'])
        data=json.loads((tmp_path/name/'user-data').read_text().split('\n',1)[1])
        assert data['ssh_pwauth'] is False and data['ssh_deletekeys'] is True and 'users' not in data
        assert data['runcmd']==[['systemctl','start','--','nginx.service']]
        assert result['booted'] is False and result['status']=='prepared_not_booted'
    assert ids[0]!=ids[1] and len(calls)==4
