"""Disposable Debian CLI acceptance with two real local Agent processes, no SSH/VM."""
import argparse
from contextlib import redirect_stdout
from datetime import datetime,timezone
import io
import json
import os
from pathlib import Path
import platform
import secrets
import subprocess
import sys
import tempfile
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
sys.path.insert(0,str(ROOT/'sg-module00-controller-agent-v0.1'))
from tools.saas.cli import main
from tools.release_identity import identity
from server_guardian_core.canonical import canonical_json
from sg00.identity import identity_create
from sg00.security import request_new,verify_response


def run(output):
    os.umask(0o077)
    release=platform.freedesktop_os_release()
    if (release.get('ID'),release.get('VERSION_ID'))!=('debian','13'):raise RuntimeError('Debian 13 userland required')
    checks=[];calls=0;agent_calls=[];secret=secrets.token_urlsafe(24)
    with tempfile.TemporaryDirectory(prefix='guardian-seven-') as tmp:
        root=Path(tmp);state=root/'state';controller=root/'controller';public=identity_create(controller,'controller')
        def local_collect(config):
            agent=json.loads(Path(config['agent_public']).read_text());request=request_new(Path(config['controller_state']),agent)
            env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1','SG_FLEET_INVENTORY':'1','PYTHONPATH':str(ROOT/'sg-module00-controller-agent-v0.1')}
            process=subprocess.run([sys.executable,'-m','sg00.agent','--state',str(Path(config['agent_public']).parent)],input=canonical_json(request),capture_output=True,timeout=30,env=env)
            assert process.returncode==0,'Agent subprocess failed'
            agent_calls.append(agent['id'])
            return verify_response(process.stdout.strip(),request,agent)
        def invoke(command,*args,expected=0,password=False):
            nonlocal calls
            stdout=io.StringIO()
            with patch('sys.stdin',io.StringIO(secret+'\n' if password else '')),redirect_stdout(stdout):
                code=main(['--state',str(state),'--json',command,*args]+(['--password-stdin'] if password else []))
            calls+=1;assert code==expected,(command,code)
            text=stdout.getvalue();assert secret not in text
            reply=json.loads(text);assert reply['ok']==(expected==0)
            return reply.get('result',reply.get('error'))
        def checked(name):checks.append(dict(name=name,status='passed'))
        with patch('tools.saas.remote_adapter.collect',side_effect=local_collect),patch('tools.saas.access_checks.collect',side_effect=local_collect):
            invoke('init','--name','owner',password=True);invoke('login','--name','owner',password=True)
            organization=invoke('org-create','--name','Pilot')['id'];other=invoke('org-create','--name','Other')['id']
            invoke('user-add','--organization',other,'--name','admin','--role','admin',password=True)
            machines=[]
            for index,group in enumerate(('pilot','later')):
                agent=root/('agent-'+str(index));identity_create(agent,'agent');(agent/'controller.json').write_text(json.dumps(public))
                ssh=root/('ssh-'+str(index));ssh.write_text('Host default\n  HostName localhost\n')
                hosts=root/('hosts-'+str(index));hosts.write_text('local subprocess transport fixture; not an SSH host key')
                spec=root/('connection-'+str(index)+'.json');spec.write_text(json.dumps(dict(ssh_config=str(ssh),known_hosts=str(hosts),controller_state=str(controller),agent_public=str(agent/'identity.json'))))
                invitation=root/('invite-'+str(index))
                result=invoke('machine-invite','--organization',organization,'--name','Synthetic '+str(index),'--connection',str(spec),'--invite-file',str(invitation))
                assert 'invite' not in result and invitation.stat().st_mode & 0o777==0o600
                machines.append(invoke('machine-enroll','--invite-file',str(invitation),'--group',group)['id'])
                invoke('machine-enroll','--invite-file',str(invitation),expected=1)
            checked('two_independent_agents_enrolled_with_single_use_private_invites')
            policy=root/'diagnostic-policy.json'
            policy.write_text(json.dumps(dict(schema='sg.machine-diagnostic-policy.v1',role='controller',listeners=[],maintenance_window=None)))
            configured=invoke('machine-policy','--organization',organization,'--machine',machines[0],'--file',str(policy))
            assert configured['revision']
            assert invoke('machine-policy','--organization',organization,'--machine',machines[0])['policy']['role']=='controller'
            checked('diagnostic_policy_persists_with_explicit_machine_role')
            listed=invoke('machine-list','--organization',organization)['items'];assert len(listed)==2;checked('persistent_machine_registry')
            fresh=invoke('machine-access-check','--organization',organization,'--machine',machines[0])
            assert fresh['status']=='fresh_agent_session_verified' and not fresh['administrative_session_verified'] and not fresh['authorizes_ssh_change']
            checked('fresh_agent_check_does_not_claim_administrative_access')
            restoration=invoke('controller-restore-check')
            assert restoration['restored_account_read_verified'] and not restoration['original_overwritten']
            checked('actual_controller_state_restore_in_isolation')
            agent_calls.clear();invoke('machine-collect','--organization',organization,'--group','pilot');assert len(agent_calls)==1;checked('selected_group_only_contacts_one_agent')
            history=invoke('machine-history','--organization',organization,'--machine',machines[0])['items'];assert len(history)==2
            invoke('baseline-accept','--organization',organization,'--machine',machines[0],'--observation',str(history[0]['id']));checked('explicit_baseline_and_history')
            invoke('dashboard','--organization',organization,'--export-dir',str(root/'dashboard'))
            assert (root/'dashboard/relatorio.html').is_file();checked('human_dashboard_and_machine_json')
            invoke('monthly-report','--organization',organization,'--month',datetime.now(timezone.utc).strftime('%Y-%m'),'--export-dir',str(root/'monthly'));checked('monthly_html_json')
            invoke('monitor-schedule','--organization',organization,'--interval','60');invoke('logout')
            result=invoke('monitor-worker');assert len(result['items'])==2;checked('scheduled_read_only_worker_without_login_session')
            invoke('login','--name','admin','--organization',other,password=True)
            invoke('machine-history','--organization',organization,'--machine',machines[0],expected=1)
            invoke('machine-policy','--organization',organization,'--machine',machines[0],expected=1)
            checked('foreign_diagnostic_policy_denied')
            invoke('controller-restore-check',expected=1)
            checked('tenant_cannot_restore_platform_state')
            invoke('machine-collect','--organization',other,'--group','pilot');checked('foreign_organization_denied')
    document=dict(schema='sg.saas.operations.acceptance.v1',status='passed',created=datetime.now(timezone.utc).isoformat(),product=identity(ROOT),os=dict(id=release['ID'],version_id=release['VERSION_ID']),python=platform.python_version(),commands_executed=calls,checks=checks,
                  scope='Local CLI calls with real SQLite and two separate one-shot Agent subprocesses; existing request/response/evidence signature verification. SSH transport replaced by a local process bridge. No VM, privileged broker, real hardening, OS reboot, network SaaS deployment or GUI acceptance. Rollout/persistence/recovery integration is separately covered with fixture system I/O.')
    output.parent.mkdir(parents=True,exist_ok=True);output.write_text(json.dumps(document,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(dict(status='passed',checks=len(checks),commands_executed=calls,output=str(output))))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True);run(parser.parse_args().output)
