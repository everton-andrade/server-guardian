"""SSH/sudo context, critical metadata, actual restore rehearsal and scoped access."""
import json
import os
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from sg00 import access_diagnostics as access,integrity_diagnostics as integrity
from tools.saas.access_review import assess_access,assess_integrity
from tools.saas.recovery_check import restore_check
from tools.saas.access_checks import AccessChecks
from tools.saas.machines import Machines
from tools.saas import SaaSError

CONTEXT=dict(user='operator',host='client.example',addr='192.0.2.10',laddr='192.0.2.20',lport=22)
SETTINGS='permitrootlogin no\npasswordauthentication no\nkbdinteractiveauthentication no\npubkeyauthentication yes\nauthenticationmethods publickey\n'


def good(text=''):return dict(status='available',exit_code=0,text=text)


class Query:
    def __init__(self):self.calls=[]
    def __call__(self,name):
        self.calls.append(name)
        return good(SETTINGS if name=='sshd_config' else '')
    def ssh_context(self,context):self.calls.append(('context',context));return good(SETTINGS)
    def sudo_user(self,name):self.calls.append(('sudo',name));return good('User '+name+' may run the following commands:\n    (ALL : ALL) ALL\n')


def accounts(root):
    (root/'passwd').write_text('root:x:0:0::/root:/bin/bash\nadmin:x:1000:27::/home/admin:/bin/bash\nservice:x:1001:1001::/srv:/usr/sbin/nologin\n')
    (root/'group').write_text('root:x:0:\nsudo:x:27:\nservice:x:1001:\n')


def test_ssh_context_is_explicit_and_primary_sudo_group_is_detected(tmp_path):
    accounts(tmp_path);query=Query();result=access.observe(query,CONTEXT,tmp_path)
    assert result['ssh']['match_context_verified'] and result['ssh']['syntax_valid']
    assert result['status']=='available' and result['accounts_total']==3
    assert next(u for u in result['accounts'] if u['name']=='admin')['admin_group'] is True
    assert assess_access(result)['issues']==[]
    assert assess_access(result)['access_change_ready'] is False


def test_default_ssh_configuration_cannot_claim_all_match_rules(tmp_path,monkeypatch):
    accounts(tmp_path);monkeypatch.setattr(access,'configured_context',lambda:(None,'default_only'))
    result=access.observe(Query(),root=tmp_path)
    assert not result['ssh']['match_context_verified'] and 'ssh_match_context_unknown' in assess_access(result)['issues']


@pytest.mark.parametrize('patch',[dict(user='root,addr=other'),dict(user='--help'),dict(host='x,y'),dict(addr='not-an-ip'),dict(laddr='$(cmd)'),dict(lport=True),dict(lport=70000)])
def test_context_arguments_cannot_escape_fixed_query(patch):
    with pytest.raises(ValueError):access.validate_context(dict(CONTEXT,**patch))


def test_sudo_listing_does_not_export_raw_commands_or_credentials():
    raw='User demo may run the following commands:\n    (ALL) NOPASSWD: ALL\n    /usr/bin/tool --secret SUPER_SECRET\n'
    result=access.sudo_listing(good(raw))
    assert result['allowed'] is True and result['nopasswd_tag_observed'] and result['unrestricted_rule_observed']
    assert 'SUPER_SECRET' not in json.dumps(result) and '/usr/bin/tool' not in json.dumps(result)
    assert access.sudo_listing(dict(status='available',exit_code=1,text='a password is required'))['allowed'] is None
    assert access.sudo_listing(dict(status='available',exit_code=1,text='User not allowed to run sudo'))['allowed'] is False


def test_missing_queries_and_accounts_are_partial_instead_of_secure(tmp_path):
    class Missing(Query):
        def __call__(self,name):return dict(status='unavailable')
        def ssh_context(self,context):return dict(status='unavailable')
    result=access.observe(Missing(),CONTEXT,tmp_path)
    assert result['status']=='partial' and result['ssh']['syntax_valid'] is None
    assert 'ssh_configuration_unknown' in assess_access(result)['issues']


def test_uid_zero_password_and_keyboard_interactive_are_separate_findings():
    result=assess_access(dict(status='available',ssh=dict(status='available',match_context_verified=True,syntax_valid=True,values=dict(permitrootlogin='prohibit-password',passwordauthentication='yes',kbdinteractiveauthentication='yes')),accounts=[dict(name='other-root',uid=0)],sudo=[]))
    assert {'ssh_direct_root_permitted','ssh_password_enabled','ssh_keyboard_interactive_enabled','additional_uid_zero'}<=set(result['issues'])
    assert not result['access_change_ready']


def test_shadow_contents_are_never_read_or_hashed_and_symlinks_are_refused(tmp_path):
    (tmp_path/'shadow').write_text('SUPER_SECRET_HASH');(tmp_path/'shadow').chmod(0o640)
    value=integrity.record(tmp_path,'shadow',os.getgid())
    assert value['sha256'] is None and 'SUPER_SECRET_HASH' not in json.dumps(value)
    (tmp_path/'passwd').symlink_to(tmp_path/'shadow')
    assert integrity.record(tmp_path,'passwd')['reason']=='symlink_not_followed'


def test_permission_violation_and_hash_drift_are_observed_without_modification(tmp_path):
    path=tmp_path/'passwd';path.write_text('version-one');path.chmod(0o666)
    before=integrity.record(tmp_path,'passwd');assert before['status']=='attention'
    path.write_text('version-two');after=integrity.record(tmp_path,'passwd')
    assert before['sha256']!=after['sha256'] and path.stat().st_mode & 0o777==0o666
    assert assess_integrity(dict(status='observed',files=[after],attention_count=1,journal={}))['status']=='attention'


def test_visible_journal_boots_are_evidence_but_not_a_new_reboot_test(tmp_path):
    current=str(uuid4());old=uuid4().hex;path=tmp_path/'boot';path.write_text(current)
    result=integrity.journal(good('-1 '+old+' Mon ...\n 0 '+current.replace('-','')+' Tue ...\n'),good('[Journal]\nStorage=volatile\n[Other]\nStorage=persistent'),path)
    assert result['previous_boot_visible'] is True and result['configured_storage']=='volatile'
    assert 'journal_persistence_disabled' in assess_integrity(dict(status='observed',attention_count=0,journal=result))['issues']
    assert integrity.journal(good(''),good(''),path)['previous_boot_visible'] is None
    assert integrity.journal(dict(status='unavailable'),good(''),path)['status']=='unknown'


@pytest.mark.parametrize('mask',[0o022,0o077])
def test_restore_rehearsal_restores_real_database_and_workspace_without_overwriting(app,mask):
    service,owner,now=app;organization=service.create_organization(owner,'Preserved')['id']
    previous=os.umask(mask)
    try:
        operations=service.store.directory/'operations';operations.mkdir(mode=0o700)
        root=operations/'fixture';root.mkdir(mode=0o700)
        file=root/'record.json';file.write_text('{"value":"original"}')
    finally:os.umask(previous)
    result=restore_check(service,owner)
    assert result['status']=='restored_in_isolation' and result['workspace_files']==1
    assert result['restored_account_read_verified'] and not result['original_overwritten'] and result['temporary_copies_removed']
    assert file.read_text()=='{"value":"original"}' and service.organization(owner,organization)['name']=='Preserved'
    assert service.whoami(owner)['role']=='platform_admin'


def test_restore_check_rejects_tenant_and_links(tenants):
    service,owner,now,a,b,_,_=tenants
    token=service.auth.login('admin','only-a-synthetic-test-password',a)
    with pytest.raises(SaaSError):restore_check(service,token)
    root=service.store.directory/'operations';root.mkdir(mode=0o700,exist_ok=True)
    (root/'bad').symlink_to(service.store.path)
    with pytest.raises(SaaSError) as error:restore_check(service,owner)
    assert error.value.code=='unsafe_state'


def test_restore_check_refuses_uncertain_dispatch(tenants):
    service,owner,now,a,b,_,_=tenants
    with service.store.transaction() as db:
        db.execute("INSERT INTO machine_operations(id,organization_id,control,machines,status,created,updated) VALUES (?,?,?,'[]','dispatching_apply',?,?)",(str(uuid4()),a,'SG-03-KPTR',now[0],now[0]))
    with pytest.raises(SaaSError) as error:restore_check(service,owner)
    assert error.value.code=='operation_busy'


def test_access_check_is_scoped_and_never_claims_admin_or_console_access(tenants):
    service,owner,now,a,b,_,_=tenants;machine=str(uuid4());agent=str(uuid4());calls=[]
    with service.store.transaction() as db:db.execute('INSERT INTO machines VALUES (?,?,?,?,?,?,?,?,?,?,?)',(machine,a,agent,'test','group',json.dumps(dict(agent_id=agent)),now[0],'{}',now[0],now[0],None))
    def collect(config):calls.append(config);return dict(status='success',server_id=agent,request_id=str(uuid4()),result=dict(inventory={}))
    checks=AccessChecks(Machines(service),collect)
    token=service.auth.login('admin','only-a-synthetic-test-password',b)
    with pytest.raises(SaaSError):checks.run(token,b,machine)
    assert calls==[]
    result=checks.run(owner,a,machine)
    assert result['status']=='fresh_agent_session_verified' and not result['authorizes_ssh_change'] and not result['administrative_session_verified'] and not result['alternate_access_verified']
    with service.store.transaction() as db:
        assert db.execute('SELECT count(*) FROM machine_access_checks').fetchone()[0]==1
        assert db.execute('SELECT count(*) FROM machine_observations').fetchone()[0]==0


def test_fresh_ssh_connection_disables_multiplexing_but_keeps_signature_verifier(monkeypatch,tmp_path):
    import sg00.controller as controller
    from sg00.identity import identity_create
    from sg00.security import process
    from server_guardian_core.canonical import canonical_json
    state=tmp_path/'controller';agent=tmp_path/'agent';public=identity_create(state,'controller');agent_public=identity_create(agent,'agent');(agent/'controller.json').write_text(json.dumps(public))
    observed=[]
    def execute(args,**kwargs):
        observed.extend(args)
        return SimpleNamespace(returncode=0,stdout=process(agent,kwargs['input']))
    monkeypatch.setattr(controller.subprocess,'run',execute)
    response=controller.exchange(tmp_path/'ssh',tmp_path/'hosts',state,agent_public,fresh_connection=True)
    assert response['server_id']==agent_public['id']
    assert all(option in observed for option in ('ControlMaster=no','ControlPath=none','ControlPersist=no','StrictHostKeyChecking=yes'))


def test_new_inventory_changes_are_distinct_from_journal_boot_history():
    before=dict(access_diagnostics=dict(ssh=dict(values={'permitrootlogin':'no'}),accounts=[{'name':'root','uid':0}]),integrity_diagnostics=dict(files=[{'path':'/etc/passwd','sha256':'a'}],journal={'current_boot_id':'one'}))
    after=json.loads(json.dumps(before));after['integrity_diagnostics']['journal']['current_boot_id']='two'
    assert Machines.drift(before,after)=={}
    after['access_diagnostics']['accounts'].append({'name':'new','uid':0})
    assert 'accounts_privileges' in Machines.drift(before,after)


def test_malformed_telemetry_is_not_rendered_as_verified_access():
    from tools.saas.diagnostic_view import describe
    raw=dict(ssh=dict(status='available',values={'permitrootlogin':['no']},match_context_verified=True,syntax_valid=True),status='available')
    checked=assess_access(raw)
    assert checked['ssh']['status']=='partial' and checked['ssh']['values']=={}
    assert assess_integrity({'status':'observed','files':None})['status']=='attention'


def test_large_transported_event_list_marks_omission_without_changing_sensor_state(monkeypatch,tmp_path):
    import sg00.inventory as inventory
    import sg00.event_sensor as sensor
    import sg00.maintenance as maintenance
    import sg00.listener_diagnostics as listener
    events=[{'seq':i,'message':'x'*1000} for i in range(20)]
    monkeypatch.setenv('SG_FLEET_INVENTORY','1');monkeypatch.setenv('SG_SECURITY_EVENTS_STATE',str(tmp_path))
    monkeypatch.setattr(sensor,'snapshot',lambda _:dict(events=list(events)))
    monkeypatch.setattr(inventory,'observe',lambda:dict(packages={'count':0,'sha256':'a'*64}))
    monkeypatch.setattr(maintenance,'observe',lambda:dict(notes=['m'*1000]*7))
    monkeypatch.setattr(listener,'observe',lambda:dict(notes=['n'*1000]*9))
    monkeypatch.setattr(access,'observe',lambda:dict(notes=['a'*1000]*6))
    monkeypatch.setattr(integrity,'observe',lambda:dict(notes=['f'*1000]*6))
    value=inventory.collect()
    assert len(json.dumps(value).encode())<48000 and value['security_events']['events']
    assert value['security_events']['transport_coverage']['omitted']>0 and len(events)==20


def test_corrupt_workspace_copy_fails_without_overwriting_original(app,monkeypatch):
    import tools.saas.recovery_check as module
    service,owner,now=app;root=service.store.directory/'operations';root.mkdir(mode=0o700);file=root/'owned.json';file.write_text('original')
    monkeypatch.setattr(module.shutil,'copyfileobj',lambda source,target,*args:target.write(b'corrupt'))
    with pytest.raises(SaaSError) as error:restore_check(service,owner)
    assert error.value.code=='restore_failed' and file.read_text()=='original'
    assert service.whoami(owner)['role']=='platform_admin'


def test_restore_check_respects_active_organization_lock(tenants):
    from tools.saas.rollouts import Rollouts
    service,owner,now,a,b,_,_=tenants;flow=Rollouts(Machines(service))
    with flow.lock(a):
        with pytest.raises(SaaSError) as error:restore_check(service,owner)
    assert error.value.code=='operation_busy'
