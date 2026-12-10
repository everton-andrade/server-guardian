"""Isolation, durable intent, drift and reports; fixture I/O is not native acceptance."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
import json
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from sg00.identity import identity_create
from tools.saas import SaaS,SaaSError
from tools.saas.machines import Machines
from tools.saas.rollouts import Rollouts
from tools.saas.reports import Reports,render,export
from tools.saas.monitor import tick
from tools.saas import remote_adapter
from sg00 import maintenance

PASSWORD='only-a-synthetic-test-password'


@pytest.fixture
def fleet(tenants,tmp_path):
    s,owner,now,a,b,_,_=tenants
    controller=tmp_path/'controller';identity_create(controller,'controller')
    specs=[]
    for i in range(3):
        agent=tmp_path/('agent'+str(i));identity_create(agent,'agent')
        ssh=tmp_path/('ssh'+str(i));ssh.write_text('Host default\n  Hostname localhost\n')
        hosts=tmp_path/('hosts'+str(i));hosts.write_text('synthetic known host pin')
        pin=tmp_path/('pin'+str(i));pin.write_text(json.dumps(dict(server_id=str(uuid4()))))
        specs.append(dict(ssh_config=str(ssh),known_hosts=str(hosts),controller_state=str(controller),agent_public=str(agent/'identity.json'),broker_pin=str(pin)))
    snapshots={};calls=[]
    def collector(config):
        calls.append(config['agent_id'])
        data=snapshots.get(config['agent_id'],dict(kernel='initial',maintenance=dict(status='available',catalog_status='current',updates=0,security_updates=0,reboot_required=False)))
        if isinstance(data,Exception):raise data
        return dict(status='success',server_id=config['agent_id'],request_id=str(uuid4()),result=dict(inventory=data))
    machines=Machines(s,collector)
    def enroll(index=0,org=a,name=None,group='pilot'):
        fresh_owner=s.auth.login('owner',PASSWORD)
        invitation=machines.invite(fresh_owner,org,name or 'machine'+str(index),specs[index])
        return machines.enroll(fresh_owner,invitation['invite'],group)['id']
    return SimpleNamespace(s=s,owner=owner,now=now,a=a,b=b,specs=specs,m=machines,enroll=enroll,snapshots=snapshots,calls=calls,tmp=tmp_path)


def admin(f,org):return f.s.auth.login('admin',PASSWORD,org)


def test_invite_expires_is_single_use_and_secret_is_not_stored(fleet):
    f=fleet;inv=f.m.invite(f.owner,f.a,'pilot',f.specs[0],60)
    assert inv['invite'].encode() not in f.s.store.path.read_bytes()
    f.m.enroll(f.owner,inv['invite'])
    with pytest.raises(SaaSError):f.m.enroll(f.owner,inv['invite'])
    inv=f.m.invite(f.owner,f.a,'expired',f.specs[1],60)
    f.now[0]+=61;owner=f.s.auth.login('owner',PASSWORD)
    with pytest.raises(SaaSError):f.m.enroll(owner,inv['invite'])


def test_foreign_invite_denied_before_network_and_machine_read_is_scoped(fleet):
    f=fleet;inv=f.m.invite(f.owner,f.a,'pilot',f.specs[0]);b=admin(f,f.b)
    with pytest.raises(SaaSError):f.m.enroll(b,inv['invite'])
    assert f.calls==[]
    machine=f.m.enroll(f.owner,inv['invite'])['id']
    for action in (lambda:f.m.history(b,f.a,machine),lambda:f.m.collect(b,f.b,machine),lambda:f.m.accept_baseline(b,f.a,machine,1)):
        with pytest.raises(SaaSError):action()
    assert len(f.calls)==1


def test_reader_cannot_enroll_collect_schedule_or_plan(fleet):
    f=fleet;f.s.create_user(f.owner,f.a,'reader','reader',PASSWORD);token=f.s.auth.login('reader',PASSWORD,f.a)
    machine=f.enroll()
    assert len(f.m.list(token,f.a))==1
    for action in (lambda:f.m.invite(token,f.a,'bad',f.specs[1]),lambda:f.m.collect(token,f.a,machine),lambda:f.m.schedule(token,f.a,60),lambda:Rollouts(f.m).plan(token,f.a,'SG-03-KPTR',[machine])):
        with pytest.raises(SaaSError):action()


def test_same_agent_cannot_be_reassigned_to_another_organization(fleet):
    f=fleet;f.enroll()
    inv=f.m.invite(f.owner,f.b,'same-host',f.specs[0])
    with pytest.raises(SaaSError):f.m.enroll(f.owner,inv['invite'])
    assert f.m.list(f.owner,f.b)==[]


def test_failed_enrollment_does_not_consume_invite(fleet):
    f=fleet;inv=f.m.invite(f.owner,f.a,'pilot',f.specs[0]);agent=json.loads(Path(f.specs[0]['agent_public']).read_text())['id']
    f.snapshots[agent]=TimeoutError('not for console')
    with pytest.raises(TimeoutError):f.m.enroll(f.owner,inv['invite'])
    f.snapshots.pop(agent)
    assert f.m.enroll(f.owner,inv['invite'])['status']=='current'


def test_concurrent_redemption_has_one_winner(fleet):
    f=fleet;inv=f.m.invite(f.owner,f.a,'pilot',f.specs[0])
    def redeem(_):
        try:f.m.enroll(f.owner,inv['invite']);return True
        except SaaSError:return False
    with ThreadPoolExecutor(max_workers=2) as pool:assert sum(pool.map(redeem,range(2)))==1
    assert len(f.m.list(f.owner,f.a))==1


def test_drift_requires_explicit_latest_baseline_and_keeps_history(fleet):
    f=fleet;machine=f.enroll();public=f.m.list(f.owner,f.a)[0]
    f.snapshots[public['agent_id']]=dict(kernel='changed',security_configuration={'values':{'fs.protected_hardlinks':0}})
    assert f.m.collect(f.owner,f.a,machine)['status']=='attention'
    latest=f.m.history(f.owner,f.a,machine)[0]
    with pytest.raises(SaaSError):f.m.accept_baseline(f.owner,f.a,machine,latest['id']-1)
    f.m.accept_baseline(f.owner,f.a,machine,latest['id'])
    assert not f.m.list(f.owner,f.a)[0]['changes']
    assert len(f.m.history(f.owner,f.a,machine))==2 and latest['changes']


def test_failures_do_not_refresh_last_verified_and_status_becomes_stale(fleet):
    f=fleet;machine=f.enroll();original=f.m.list(f.owner,f.a)[0];f.snapshots[original['agent_id']]=TimeoutError('private')
    assert f.m.collect(f.owner,f.a,machine)==dict(id=machine,status='unavailable',error='collection_failed')
    assert f.m.list(f.owner,f.a)[0]['last_verified']==original['last_verified']
    f.snapshots.pop(original['agent_id']);f.m.collect(f.owner,f.a,machine)
    f.now[0]+=3601;owner=f.s.auth.login('owner',PASSWORD)
    assert f.m.list(owner,f.a)[0]['status']=='stale'


def test_machine_group_selection_does_not_contact_other_groups(fleet):
    f=fleet;one=f.enroll();f.enroll(1,group='later');f.enroll(2,org=f.b)
    f.calls.clear();result=f.m.collect_group(f.owner,f.a,'pilot')
    assert [r['id'] for r in result]==[one] and len(f.calls)==1


def test_old_agents_are_not_presented_as_healthy_when_maintenance_unknown(fleet):
    f=fleet;machine=f.enroll();agent=f.m.list(f.owner,f.a)[0]['agent_id'];f.snapshots[agent]={'kernel':'initial'}
    f.m.collect(f.owner,f.a,machine);public=f.m.list(f.owner,f.a)[0]
    assert public['status']=='attention' and 'maintenance_unknown' in public['issues'] and 'reboot_unknown' in public['issues']


def test_schedule_persists_without_user_session_and_suspension_stops_worker(fleet):
    f=fleet;f.enroll();f.m.schedule(f.owner,f.a,60);f.calls.clear()
    assert len(tick(f.m)['items'])==1
    assert tick(f.m)['items']==[]
    f.now[0]+=61;fresh=SaaS(f.s.store.directory,clock=lambda:f.now[0]);m=Machines(fresh,f.m.collector)
    assert len(tick(m)['items'])==1
    owner=fresh.auth.login('owner',PASSWORD);fresh.set_organization_active(owner,f.a,False);f.now[0]+=61
    assert tick(m)['items']==[]


def test_schedule_and_manual_tick_do_not_apply_any_controls(fleet,monkeypatch):
    f=fleet;f.enroll();f.m.schedule(f.owner,f.a,60)
    monkeypatch.setattr(remote_adapter.WorkflowAdapter,'action',lambda *a,**k:pytest.fail('Monitoring must never apply controls'))
    assert f.m.tick(f.owner,f.a)['status']=='collected'
    assert f.m.tick(f.owner,f.a)['status']=='not_due'


class Engine:
    def __init__(self):self.calls=[];self.status='pending_reboot';self.fail=False
    def plan(self,directory,selected,control):
        self.calls.append(('plan',[m['id'] for m in selected]));directory.mkdir(mode=0o700)
        return dict(plan_hash='a'*64,control=control)
    def action(self,directory,action,approval):
        self.calls.append((action,directory.name))
        if self.fail:raise TimeoutError('private details')
        return dict(status='restored' if action=='recover' else self.status,steps=[])


def test_rollout_binds_explicit_machines_and_recovery_needs_confirmation(fleet):
    f=fleet;first=f.enroll();f.enroll(1,group='later');engine=Engine();ops=Rollouts(f.m,engine)
    plan=ops.plan(f.owner,f.a,'SG-03-KPTR',[first])
    assert engine.calls==[('plan',[first])]
    with pytest.raises(SaaSError):ops.action(f.owner,f.a,plan['id'],'apply','wrong')
    result=ops.action(f.owner,f.a,plan['id'],'apply',plan['approval'])
    assert result['status']=='pending_reboot'
    with pytest.raises(SaaSError):ops.action(f.owner,f.a,plan['id'],'recover')
    assert ops.action(f.owner,f.a,plan['id'],'recover',confirm=True)['status']=='restored'


def test_uncertain_dispatch_is_durable_and_cannot_be_reapplied_blindly(fleet):
    f=fleet;first=f.enroll();engine=Engine();ops=Rollouts(f.m,engine);plan=ops.plan(f.owner,f.a,'SG-03-KPTR',[first]);engine.fail=True
    with pytest.raises(SaaSError):ops.action(f.owner,f.a,plan['id'],'apply',plan['approval'])
    assert ops.show(f.owner,f.a,plan['id'])['status']=='needs_review'
    count=len(engine.calls)
    with pytest.raises(SaaSError):ops.action(f.owner,f.a,plan['id'],'apply',plan['approval'])
    assert len(engine.calls)==count
    engine.fail=False;engine.status='pending_reboot'
    assert ops.action(f.owner,f.a,plan['id'],'verify')['status']=='pending_reboot'


def test_cross_tenant_plan_and_operation_cannot_dispatch(fleet):
    f=fleet;first=f.enroll();foreign=f.enroll(1,org=f.b);engine=Engine();ops=Rollouts(f.m,engine)
    with pytest.raises(SaaSError):ops.plan(admin(f,f.a),f.a,'SG-03-KPTR',[first,foreign])
    assert engine.calls==[]
    plan=ops.plan(f.owner,f.a,'SG-03-KPTR',[first])
    with pytest.raises(SaaSError):ops.action(admin(f,f.b),f.b,plan['id'],'recover',confirm=True)
    assert len(engine.calls)==1


def test_pin_change_blocks_a_previously_approved_operation(fleet):
    f=fleet;first=f.enroll();engine=Engine();ops=Rollouts(f.m,engine);plan=ops.plan(f.owner,f.a,'SG-03-KPTR',[first])
    Path(f.specs[0]['known_hosts']).write_text('changed')
    with pytest.raises(ValueError):ops.action(f.owner,f.a,plan['id'],'apply',plan['approval'])
    assert len(engine.calls)==1


def test_monthly_filters_utc_and_html_escapes_names(fleet):
    f=fleet;f.now[0]=datetime(2026,12,9,tzinfo=timezone.utc).timestamp();f.owner=f.s.auth.login('owner',PASSWORD)
    machine=f.enroll(name='<script>alert(1)</script>');reports=Reports(f.m)
    doc=reports.monthly(f.owner,f.a,'2026-12')
    assert len(doc['observations'])==1 and reports.monthly(f.owner,f.a,'2026-11')['observations']==[]
    page=render(doc);assert '<script>' not in page and '&lt;script&gt;' in page
    result=export(doc,f.tmp/'export');assert Path(result['html']).stat().st_mode & 0o777==0o600
    with pytest.raises(FileExistsError):export(doc,f.tmp/'export')
    with pytest.raises(SaaSError):reports.monthly(admin(f,f.b),f.a,'2026-12')


@pytest.mark.parametrize('month',['2026-13','2026-00','bad','0000-01'])
def test_invalid_report_month_fails_cleanly(fleet,month):
    with pytest.raises(SaaSError):Reports(fleet.m).monthly(fleet.owner,fleet.a,month)


def test_apt_observer_is_read_only_and_never_claims_freshness_without_catalog(tmp_path):
    calls=[]
    def run(command,**kwargs):
        calls.append(command)
        return SimpleNamespace(stdout='Listing...\ncurl/bookworm-security 1 amd64 [upgradable from: 0]\nvim/bookworm 2 amd64 [upgradable from: 1]\n')
    result=maintenance.observe(lists=tmp_path/'missing',reboot=tmp_path/'none',run=run)
    assert result['updates']==2 and result['security_updates']==1
    assert result['catalog_status']=='unknown' and result['reboot_required'] is None
    assert calls==[['/usr/bin/apt','list','--upgradable']]


def test_apt_unavailable_and_old_catalog_are_not_reported_as_current(tmp_path):
    def fail(*a,**k):raise FileNotFoundError()
    assert maintenance.observe(lists=tmp_path,reboot=tmp_path/'none',run=fail)['status']=='unavailable'
    package=tmp_path/'test_Packages';package.write_text('')
    result=maintenance.observe(now=package.stat().st_mtime+90000,lists=tmp_path,reboot=tmp_path/'none',run=lambda *a,**k:SimpleNamespace(stdout=''))
    assert result['catalog_status']=='stale'


def test_existing_account_database_gains_additive_operations_tables_without_reset(app):
    s,owner,now=app;organization=s.create_organization(owner,'Before update')['id']
    again=SaaS(s.store.directory,clock=lambda:now[0])
    assert again.organization(owner,organization)['name']=='Before update'
    with again.store.transaction() as db:
        assert db.execute('SELECT version FROM metadata').fetchone()[0]==1
        assert db.execute('SELECT version FROM operations_metadata').fetchone()[0]==1


def test_real_workflow_bridge_uses_signed_receipts_and_preserves_peer_during_recovery(fleet,monkeypatch):
    """Real workflow, crypto and persistence engine; SSH, procfs and boot are fixtures."""
    import sqlite3
    from server_guardian_core.canonical import canonical_json
    import sg00.controller as controller
    import sg00.security as security
    import orchestrator
    import control_plans
    import operator_flow
    from sg00.security import request_new as audit_request,process,verify_response
    from control_broker import request_new,verify_receipt
    from p2_execution_receipts import initialize_key,public_identity,_signed_document
    from persistent_sysctl import Configuration,PersistentTransactions
    from sysctl_engine import Transactions
    f=fleet;roots={};values={};boots={}
    controller_doc=json.loads((Path(f.specs[0]['controller_state'])/'identity.json').read_text())
    for i,spec in enumerate(f.specs[:2]):
        (Path(spec['agent_public']).parent/'controller.json').write_text(json.dumps(controller_doc))
        root=f.tmp/('broker-'+str(i));root.mkdir(mode=0o700);(root/'etc/sysctl.d').mkdir(parents=True, mode=0o755)
        initialize_key(root,require_root=False);pin=dict(public_identity(root,require_root=False),server_id=str(uuid4()))
        Path(spec['broker_pin']).write_text(json.dumps(pin));roots[pin['server_id']]=root;values[pin['server_id']]=0;boots[pin['server_id']]='boot-1'
    monkeypatch.setattr(security,'collect',lambda:dict(hostname='synthetic',distribution='debian',version='13'))
    def exchange(ssh,hosts,state,agent,**kwargs):
        request=audit_request(state,agent)
        path=next(Path(spec['agent_public']).parent for spec in f.specs if json.loads(Path(spec['agent_public']).read_text())['id']==agent['id'])
        return verify_response(process(path,canonical_json(request)),request,agent)
    monkeypatch.setattr(controller,'exchange',exchange);monkeypatch.setattr(orchestrator,'exchange',exchange);monkeypatch.setattr(control_plans,'exchange',exchange)
    f.m.collector=remote_adapter.collect
    first=f.enroll();second=f.enroll(1,group='later')
    calls=[]
    def remote(target,state,pin,control,tx,action,plan_hash,expected):
        root=roots[pin['server_id']];key=pin['server_id'];calls.append((key,action))
        class Memory:
            def read(self):return values[key]
            def write(self,value):values[key]=value
        req=request_new(state,pin,control,tx,action,plan_hash,expected)
        with sqlite3.connect(root/'journal.sqlite') as db:
            result=PersistentTransactions(Transactions(db)).execute(control,tx,control.binding(plan_hash,expected),action,boots[key],Memory(),expected,Configuration(control,root,False))
        result['applicable']=True
        receipt=_signed_document(root,dict(schema='sg.controls.receipt.v1',control=control.declaration,request=req,result=result),require_root=False)
        verify_receipt(receipt,pin,controller_doc,req)
        return receipt
    monkeypatch.setattr(control_plans,'remote',remote);monkeypatch.setattr(operator_flow,'remote',remote)
    ops=Rollouts(f.m);plan=ops.plan(f.owner,f.a,'SG-03-KPTR',[first,second])
    calls.clear();applied=ops.action(f.owner,f.a,plan['id'],'apply',plan['approval'])
    assert applied['status']=='pending_reboot'
    assert sum(action=='apply' for _,action in calls)==1
    assert sorted(values.values())==[0,2]
    recovering=ops.action(f.owner,f.a,plan['id'],'recover',confirm=True)
    assert values=={key:0 for key in values}
    assert recovering['status']!='completed'
    # Simulated changed boot; the persistent engine must verify restoration before success.
    for key in boots:boots[key]='boot-2'
    checked=ops.action(f.owner,f.a,plan['id'],'verify')
    states=[s['status'] for s in checked['result']['steps']]
    assert states==['restored','queued']
    assert len([a for _,a in calls if a=='apply'])==1


def test_duplicate_observation_never_refreshes_verified_time(fleet):
    f=fleet;machine=f.enroll()
    with f.s.store.transaction() as db:config=json.loads(db.execute('SELECT connection FROM machines WHERE id=?',(machine,)).fetchone()[0])
    reply=f.m.collector(config);f.m.collector=lambda _:reply
    f.m.collect(f.owner,f.a,machine);last=f.m.list(f.owner,f.a)[0]['last_verified'];f.now[0]+=1
    with pytest.raises(SaaSError):f.m.collect(f.owner,f.a,machine)
    assert f.m.list(f.owner,f.a)[0]['last_verified']==last


def test_worker_limit_rotates_oldest_machine_instead_of_starving_peers(fleet):
    f=fleet;first=f.enroll();second=f.enroll(1);f.m.schedule(f.owner,f.a,60)
    one=tick(f.m,1)['items'][0]['id'];f.now[0]+=61
    two=tick(f.m,1)['items'][0]['id']
    assert {one,two}=={first,second}


def test_additive_upgrade_of_actual_account_only_schema_preserves_login(app):
    s,owner,now=app;organization=s.create_organization(owner,'Existing account')['id']
    with s.store.transaction() as db:
        for name in ('machine_access_checks','machine_diagnostic_policies','machine_diagnostic_policy_history','machine_observations','machine_operations','machine_schedules','machine_invites','machines','operations_metadata'):
            db.execute('DROP TABLE '+name)
    upgraded=SaaS(s.store.directory,clock=lambda:now[0])
    assert upgraded.organization(owner,organization)['name']=='Existing account'
    assert upgraded.auth.login('owner',PASSWORD)
    with upgraded.store.transaction() as db:assert db.execute('SELECT count(*) FROM machines').fetchone()[0]==0


def test_parallel_operation_lock_prevents_second_dispatch(fleet):
    f=fleet;machine=f.enroll();engine=Engine();ops=Rollouts(f.m,engine)
    with ops.lock(f.a):
        with pytest.raises(SaaSError) as error:ops.plan(f.owner,f.a,'SG-03-KPTR',[machine])
    assert error.value.code=='operation_busy' and engine.calls==[]


def test_invalid_connection_never_creates_partial_invitation(fleet):
    f=fleet
    with pytest.raises(ValueError):f.m.invite(f.owner,f.a,'bad',dict(shell='arbitrary command'))
    with f.s.store.transaction() as db:assert db.execute('SELECT count(*) FROM machine_invites').fetchone()[0]==0


def test_new_plan_cannot_bypass_an_uncertain_operation_and_cancel_is_only_pre_apply(fleet):
    f=fleet;machine=f.enroll();ops=Rollouts(f.m,Engine());plan=ops.plan(f.owner,f.a,'SG-03-KPTR',[machine])
    with pytest.raises(SaaSError):ops.plan(f.owner,f.a,'SG-03-KPTR',[machine])
    assert ops.cancel(f.owner,f.a,plan['id'],True)['status']=='cancelled'
    plan=ops.plan(f.owner,f.a,'SG-03-KPTR',[machine]);ops.action(f.owner,f.a,plan['id'],'apply',plan['approval'])
    with pytest.raises(SaaSError):ops.cancel(f.owner,f.a,plan['id'],True)
    with pytest.raises(SaaSError):ops.plan(f.owner,f.a,'SG-03-KPTR',[machine])


def test_generated_handoff_does_not_invalidate_runtime_but_catalog_does(tmp_path):
    from tools.release_identity import identity
    (tmp_path/'release').mkdir();(tmp_path/'release/product.json').write_text(json.dumps(dict(schema='sg.product.v1',state_contract='sg00-state-v1')))
    (tmp_path/'intelligence').mkdir();(tmp_path/'intelligence/STATE.json').write_text('{}')
    before=identity(tmp_path)['runtime_sha256']
    (tmp_path/'intelligence/STATE.json').write_text('{"new_evidence":true}')
    assert identity(tmp_path)['runtime_sha256']==before
    (tmp_path/'intelligence/pilot.json').write_text('{}')
    assert identity(tmp_path)['runtime_sha256']!=before


def test_html_renderer_works_in_a_fresh_process_without_sg00_path_setup(tmp_path):
    import os,subprocess,sys
    root=Path(__file__).resolve().parents[2]
    document=dict(organization_id='synthetic',machines=[],guidance='Read only')
    process=subprocess.run([sys.executable,'-c','import json,sys; from tools.saas.reports import render; assert "Server Guardian" in render(json.load(sys.stdin))'],input=json.dumps(document),capture_output=True,text=True,cwd=tmp_path,env={**os.environ,'PYTHONPATH':str(root),'PYTHONDONTWRITEBYTECODE':'1'})
    assert process.returncode==0,process.stderr
