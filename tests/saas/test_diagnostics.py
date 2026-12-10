"""Read-only diagnostics: exact parsing, policy scope, missing coverage and budgets."""
import copy
from datetime import datetime,timezone
import json
import os
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from sg00 import update_diagnostics as updates,listener_diagnostics as network
from sg00.diagnostic_queries import Queries,COMMANDS
from tools.saas import SaaSError
from tools.saas.machines import Machines
from tools.saas.diagnostic_policy import Policies,validate,assess_updates,assess_listeners
from tools.saas.reports import Reports,render

POLICY=dict(schema='sg.machine-diagnostic-policy.v1',role='controller',listeners=[dict(protocol='tcp',port=22,addresses=['127.0.0.0/8','::1/128'],service='ssh.service')],maintenance_window=dict(timezone='UTC',days=[6],start='02:00',end='04:00'))


def good(text,code=0):return dict(status='available',exit_code=code,text=text)


def configuration_query(name):
    return {
        'unattended_package':good('ii '),
        'apt_config':good('APT::Periodic::Enable "1";\nAPT::Periodic::Unattended-Upgrade "1";\nUnattended-Upgrade::Automatic-Reboot "false";\nAcquire::http::Proxy "http://user:SUPER_SECRET@proxy/";\nUnattended-Upgrade::Origins-Pattern:: "origin=Debian,codename=trixie-security";'),
        'upgrade_timer':good('LoadState=loaded\nActiveState=active\nUnitFileState=enabled\nLastTriggerUSec=Tue 2026-12-08 12:00:00 UTC\nNextElapseUSecRealtime=Wed 2026-12-09 12:00:00 UTC'),
        'upgrade_service':good('LoadState=loaded\nResult=success\nExecMainStatus=0\nExecMainStartTimestamp=Tue 2026-12-08 12:00:00 UTC\nExecMainExitTimestamp=Tue 2026-12-08 12:00:01 UTC'),
    }[name]


def listener(address='127.0.0.1',units=None,coverage='available',port=22):
    return dict(protocol='tcp',port=port,address=address,interface='lo',units=['ssh.service'] if units is None else units,service_coverage=coverage,processes=[])


def observation(*items,status='available',truncated=False):return dict(schema='sg.listener-diagnostics.v1',status=status,items=list(items),truncated=truncated)


def test_effective_apt_configuration_is_filtered_and_stamps_are_not_package_proof(tmp_path):
    marker=tmp_path/'stamp';marker.write_text('');now=marker.stat().st_mtime+10
    result=updates.observe(configuration_query,now,marker)
    assert result['configuration']['configured'] is True and result['status']=='available'
    assert result['configuration']['automatic_reboot'] is False
    assert 'SUPER_SECRET' not in json.dumps(result) and 'Proxy' not in json.dumps(result)
    assert result['last_periodic_upgrade_stamp']['status']=='observed'
    assert result['window_enforcement']=='not_verified'
    assert assess_updates(dict(automatic_updates=result),POLICY)['status']=='observed'


@pytest.mark.parametrize('text,expected',[
    ('',False),('APT::Periodic::Unattended-Upgrade "1";',True),
    ('APT::Periodic::Enable "0";\nAPT::Periodic::Unattended-Upgrade "always";',False),
    ('APT::Periodic::Unattended-Upgrade "always";',True),
    ('APT::Periodic::Unattended-Upgrade "00";',False),
    ('APT::Periodic::Unattended-Upgrade "invalid";',None),
])
def test_apt_defaults_global_disable_and_invalid_values(text,expected):
    assert updates.configuration(text)['configured'] is expected


def test_unknown_queries_never_turn_into_disabled_or_successful_updates(tmp_path):
    result=updates.observe(lambda _:dict(status='unavailable'),upgrade_stamp=tmp_path/'missing')
    assert result['status']=='partial' and result['package_installed'] is None
    assert result['configuration']['status']=='unavailable'
    assert 'automatic_updates_last_attempt_unknown' in assess_updates(dict(automatic_updates=result),None)['issues']


def test_failure_and_reboot_are_visible_without_assuming_window_enforcement(tmp_path):
    def query(name):
        if name=='upgrade_service':return good('LoadState=loaded\nResult=exit-code\nExecMainStatus=1\nExecMainStartTimestamp=Yesterday')
        if name=='apt_config':return good('APT::Periodic::Unattended-Upgrade "1";\nUnattended-Upgrade::Automatic-Reboot "true";')
        return configuration_query(name)
    result=assess_updates(dict(automatic_updates=updates.observe(query,upgrade_stamp=tmp_path/'none')),POLICY)
    assert {'automatic_updates_attempt_failed','automatic_reboot_enabled'}<=set(result['issues'])
    assert result['approved_window']==POLICY['maintenance_window'] and result['window_enforcement']=='not_verified'


def test_future_stamp_is_inconclusive_and_query_allowlist_cannot_execute_arbitrary_commands(tmp_path):
    stamp=tmp_path/'stamp';stamp.write_text('')
    assert updates.stamp(stamp,stamp.stat().st_mtime-100)['status']=='unavailable'
    with pytest.raises(ValueError):Queries()('apt-get upgrade')
    assert all('upgrade' not in command[1:] for command in COMMANDS.values())


def test_listener_association_uses_cgroup_and_keeps_wildcard_ipv6_and_missing_processes(tmp_path):
    (tmp_path/'42').mkdir();(tmp_path/'42/cgroup').write_text('0::/system.slice/ssh.service\n')
    links=network.interfaces('[{"ifname":"lo","addr_info":[{"local":"127.0.0.1"},{"local":"::1"}]}]')
    rows='tcp LISTEN 0 128 127.0.0.1:22 0.0.0.0:* users:(("sshd",pid=42,fd=3))\ntcp LISTEN 0 128 [::]:8080 [::]:*\nudp UNCONN 0 0 [fe80::1%eth0]:5353 [::]:*'
    result=network.listeners(rows,links,tmp_path)
    assert result['items'][0]['units']==['ssh.service'] and result['items'][0]['interface']=='lo'
    assert result['items'][1]['binding']=='wildcard' and result['items'][1]['service_coverage']=='partial'
    assert result['items'][2]['interface']=='eth0'


def test_port_policy_distinguishes_binding_and_role_without_inventing_defaults():
    expected=assess_listeners(observation(listener()),POLICY)
    assert expected['status']=='within_policy'
    assert assess_listeners(observation(listener('0.0.0.0')),POLICY)['status']=='attention'
    assert assess_listeners(observation(listener('::1')),POLICY)['status']=='within_policy'
    other=copy.deepcopy(POLICY);other['role']='agent';other['listeners']=[]
    assert assess_listeners(observation(listener()),other)['status']=='attention'
    assert assess_listeners(observation(listener()),None)['status']=='policy_required'
    assert len(assess_listeners(observation(listener()),None)['items'])==1


def test_missing_wrong_or_partial_service_cannot_satisfy_service_policy():
    assert assess_listeners(observation(listener(units=[],coverage='partial')),POLICY)['status']=='unknown'
    assert assess_listeners(observation(listener(units=['rogue.service'])),POLICY)['status']=='attention'
    assert assess_listeners(observation(listener(units=['ssh.service','rogue.service'])),POLICY)['status']=='attention'
    assert assess_listeners(observation(listener(),truncated=True),POLICY)['status']=='unknown'
    assert assess_listeners(dict(status='unavailable'),POLICY)['status']=='unknown'


@pytest.mark.parametrize('bad',[None,{},dict(protocol='tcp',port='22',address='127.0.0.1'),dict(protocol='tcp',port=22,address='bad-ip')])
def test_malformed_signed_listener_telemetry_stays_inconclusive(bad):
    assert assess_listeners(observation(bad),POLICY)['status']=='unknown'


@pytest.mark.parametrize('change',[
    dict(role='server'),dict(role=[]),dict(maintenance_window=dict(timezone='Wrong/Timezone',days=[6],start='02:00',end='04:00')),
    dict(maintenance_window=dict(timezone='UTC',days=[7],start='02:00',end='04:00')),
    dict(maintenance_window=dict(timezone='UTC',days=[1,1],start='02:00',end='04:00')),
    dict(maintenance_window=dict(timezone='UTC',days=[6],start='02:00',end='02:00')),
    dict(listeners=[dict(protocol='tcp',port=True,addresses=['*'])]),
    dict(listeners=[dict(protocol='tcp',port=22,addresses=['broken'])]),
    dict(listeners=[dict(protocol='tcp',port=22,addresses=['*'],command='close port')]),
])
def test_invalid_diagnostic_policies_are_rejected(change):
    with pytest.raises(SaaSError):validate(dict(POLICY,**change))


def test_overnight_window_is_only_a_declaration_and_empty_allowlist_is_explicit():
    policy=copy.deepcopy(POLICY);policy['maintenance_window']['start']='23:00';policy['maintenance_window']['end']='01:00';policy['listeners']=[]
    assert validate(policy)==policy
    assert assess_updates({},policy)['window_enforcement']=='not_verified'


@pytest.fixture
def scoped_machine(tenants):
    s,owner,now,a,b,_,_=tenants;machine=str(uuid4())
    inventory=dict(maintenance=dict(status='available',catalog_status='current',updates=0,reboot_required=None,automatic_updates=updates.observe(configuration_query)),listener_diagnostics=observation(listener()),security_configuration=dict(values={'fs.protected_hardlinks':1}))
    with s.store.transaction() as db:
        db.execute('INSERT INTO machines VALUES (?,?,?,?,?,?,?,?,?,?,?)',(machine,a,str(uuid4()),'diagnostic fixture','pilot','{}',now[0],json.dumps(inventory),now[0],now[0],None))
        db.execute('INSERT INTO machine_observations(machine_id,request_id,at,inventory,response,drift) VALUES (?,?,?,?,?,?)',(machine,str(uuid4()),now[0],json.dumps(inventory),'{}','{}'))
    return s,owner,now,a,b,machine,inventory


def test_policy_scope_admin_only_and_history_revisions_survive_restart(scoped_machine):
    s,owner,now,a,b,machine,_=scoped_machine;m=Machines(s);policies=Policies(m)
    admin_b=s.auth.login('admin','only-a-synthetic-test-password',b)
    with pytest.raises(SaaSError):policies.get(admin_b,b,machine)
    for role in ('reader','operator'):
        s.create_user(owner,a,role,role,'only-a-synthetic-test-password');token=s.auth.login(role,'only-a-synthetic-test-password',a)
        with pytest.raises(SaaSError):policies.set(token,a,machine,POLICY)
    first=policies.set(owner,a,machine,POLICY)
    second=policies.set(owner,a,machine,dict(POLICY,role='agent'))
    assert second['revision']>first['revision']
    from tools.saas import SaaS
    restored=Policies(Machines(SaaS(s.store.directory,clock=lambda:now[0])))
    assert restored.get(owner,a,machine)['policy']['role']=='agent'
    with s.store.transaction() as db:assert db.execute('SELECT count(*) FROM machine_diagnostic_policy_history').fetchone()[0]==2


def test_dashboard_has_readable_diagnostics_and_does_not_apply_any_configuration(scoped_machine):
    s,owner,now,a,b,machine,_=scoped_machine;m=Machines(s);policies=Policies(m)
    policies.set(owner,a,machine,POLICY);doc=Reports(m).dashboard(owner,a)
    assert doc['machines'][0]['diagnostics']['listeners']['status']=='within_policy'
    html=render(doc)
    assert 'unattended-upgrades instalado' in html and 'ssh.service' in html and 'Internet' in html
    assert 'Janela declarada' in html and 'não foi verificada' in html


def test_observer_output_budget_keeps_truncation_visible(tmp_path):
    rows='\n'.join('tcp LISTEN 0 128 127.0.0.1:'+str(p)+' 0.0.0.0:*' for p in range(1000,1200))
    def query(name):return good('[]' if name=='interfaces' else rows)
    result=network.observe(query,tmp_path)
    assert result['truncated'] and result['status']=='partial'
    assert len(json.dumps(result).encode())<12000


def test_agent_signed_envelope_stays_bounded_without_dropping_safety_checks(monkeypatch,tmp_path):
    from sg00 import inventory,maintenance,event_sensor
    from sg00.identity import identity_create
    from sg00.security import process,request_new,verify_response
    from server_guardian_core.canonical import canonical_json
    large={'count':100,'sha256':'a'*64,'items':['x'*1000]*45}
    monkeypatch.setenv('SG_FLEET_INVENTORY','1');monkeypatch.setenv('SG_SECURITY_EVENTS_STATE',str(tmp_path))
    monkeypatch.setattr(inventory,'observe',lambda:dict(packages=copy.deepcopy(large)))
    monkeypatch.setattr(maintenance,'observe',lambda:dict(automatic_updates={'status':'partial','notes':['x'*1000]*6}))
    monkeypatch.setattr(network,'observe',lambda:observation())
    monkeypatch.setattr(event_sensor,'snapshot',lambda _:dict(events=['e'*1000]*20))
    controller=tmp_path/'controller';agent=tmp_path/'agent';public=identity_create(controller,'controller');agent_public=identity_create(agent,'agent')
    (agent/'controller.json').write_text(json.dumps(public))
    request=request_new(controller,agent_public);response=process(agent,canonical_json(request));checked=verify_response(response,request,agent_public)
    assert len(response)<65536
    section=checked['result']['inventory']['fleet']['packages']
    assert 'items' not in section and section['sha256']=='a'*64 and section['count']==100
    assert checked['result']['inventory']['security_events']['events']


def test_local_command_runs_in_fresh_debian_python_without_session(tmp_path):
    import subprocess,sys
    root=Path(__file__).resolve().parents[2]
    output=tmp_path/'report'
    completed=subprocess.run([sys.executable,str(root/'guardian-diagnostics.py'),'--output',str(output)],capture_output=True,text=True,cwd=tmp_path,env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1'},timeout=30)
    assert completed.returncode==0 and 'Traceback' not in completed.stderr
    report=json.loads((output/'relatorio.json').read_text())
    assert report['machines'][0]['diagnostics']['listeners']['internet_exposure']=='not_verified'
    assert 'não houve' in (output/'relatorio.html').read_text().lower()
    assert (output/'relatorio.json').stat().st_mode & 0o777==0o600


def test_query_timeout_and_exit_failures_are_inconclusive(monkeypatch):
    import subprocess
    import sg00.diagnostic_queries as module
    def fail(*args,**kwargs):raise subprocess.TimeoutExpired('fixed-query',1)
    monkeypatch.setattr(module.subprocess,'run',fail)
    result=Queries()('upgrade_service')
    assert result['status']=='unavailable' and 'text' not in result
