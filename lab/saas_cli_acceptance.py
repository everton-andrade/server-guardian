"""Bounded CLI acceptance on Debian 13 userland, using disposable synthetic state."""
import argparse
from contextlib import closing
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import platform
import secrets
import shutil
import sqlite3
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from tools.release_identity import identity


def run(output):
    os_release=platform.freedesktop_os_release()
    if (os_release.get('ID'),os_release.get('VERSION_ID'))!=('debian','13'):
        raise RuntimeError('Esta aceitação exige userland Debian 13; não substitua a identificação do sistema.')
    checks=[];calls=0;passwords=[secrets.token_urlsafe(24) for _ in range(3)];tokens=[]
    with tempfile.TemporaryDirectory(prefix='sg-saas-cli-') as temp:
        work=Path(temp);state=work/'state'
        def invoke(name,*args,secret=None,session=None,directory=None,expected=0):
            nonlocal calls
            current=directory or state
            command=[sys.executable,str(ROOT/'guardian-saas.py'),'--state',str(current),'--json']
            if session:command+=['--session-file',str(session)]
            command += [name,*args]
            if secret is not None:command+=['--password-stdin']
            p=subprocess.run(command,input=secret+'\n' if secret is not None else '',capture_output=True,text=True,cwd=work,timeout=30,env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1'})
            calls+=1
            assert p.returncode==expected,(name,p.returncode)
            for value in passwords+tokens:assert value not in p.stdout+p.stderr,'Secret appeared in CLI output'
            document=json.loads(p.stdout);assert document['ok']==(expected==0)
            return document.get('result',document.get('error'))
        def checked(name):checks.append(dict(name=name,status='passed'))
        invoke('init','--name','owner',secret=passwords[0]);invoke('init','--name','other',secret=passwords[0],expected=1);checked('bootstrap_once')
        invoke('login','--name','owner',secret=passwords[0]);tokens.append((state/'session.token').read_text().strip())
        assert state.stat().st_mode & 0o777==0o700 and (state/'session.token').stat().st_mode & 0o777==0o600;checked('private_state_and_session')
        a=invoke('org-create','--name','Synthetic A')['id'];b=invoke('org-create','--name','Synthetic B')['id'];assert a!=b
        assert len(invoke('org-list')['items'])==2;checked('organizations_persist_across_processes')
        admin=invoke('user-add','--organization',a,'--name','admin','--role','admin',secret=passwords[0])['id']
        reader=invoke('user-add','--organization',a,'--name','reader','--role','reader',secret=passwords[0])['id']
        invoke('user-add','--organization',b,'--name','admin','--role','admin',secret=passwords[0])
        sa=state/'a.session-token';sr=state/'reader.session-token';sb=state/'b.session-token'
        for name,org,path in [('admin',a,sa),('reader',a,sr),('admin',b,sb)]:
            invoke('login','--name',name,'--organization',org,secret=passwords[0],session=path);tokens.append(path.read_text().strip())
        invoke('org-show','--organization',a,session=sa)
        assert invoke('org-show','--organization',b,session=sa,expected=1)['code']=='not_found_or_forbidden';checked('cross_organization_denied')
        invoke('user-role','--organization',a,'--user',reader,'--role','admin',session=sr,expected=1);checked('reader_cannot_escalate')
        invoke('user-role','--organization',a,'--user',reader,'--role','operator')
        invoke('whoami',session=sr,expected=1);checked('role_change_revokes_sessions')
        invoke('user-state','--organization',a,'--user',admin,'--status','disabled',expected=1);checked('last_administrator_preserved')
        invoke('org-state','--organization',b,'--status','suspended');invoke('whoami',session=sb,expected=1)
        invoke('org-state','--organization',b,'--status','active');invoke('whoami',session=sb,expected=1);checked('suspension_revokes_without_reviving_sessions')
        for _ in range(5):invoke('login','--name','owner',secret='wrong-synthetic-password',expected=1)
        invoke('login','--name','owner',secret=passwords[0],expected=1);checked('login_throttling')
        invoke('recover-platform','--name','owner','--confirm',secret=passwords[1])
        invoke('whoami',expected=1);invoke('whoami',session=sa,expected=1)
        recovered=state/'recovered.session-token';invoke('login','--name','owner',secret=passwords[1],session=recovered);tokens.append(recovered.read_text().strip());checked('local_recovery_revokes_all_sessions')
        events=invoke('audit',session=recovered)['items'];assert any(e['action']=='local_platform_recovery' for e in events);checked('administrative_audit')
        snapshot=work/'snapshot.sqlite3';fd=os.open(snapshot,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600);os.close(fd)
        with closing(sqlite3.connect(state/'saas.sqlite3')) as source,closing(sqlite3.connect(snapshot)) as target:source.backup(target)
        restored=work/'restored';restored.mkdir(mode=0o700);shutil.copyfile(snapshot,restored/'saas.sqlite3');(restored/'saas.sqlite3').chmod(0o600)
        invoke('recover-platform','--name','owner','--confirm',secret=passwords[2],directory=restored)
        invoke('whoami',session=recovered,directory=restored,expected=1)
        invoke('login','--name','owner',secret=passwords[2],directory=restored)
        assert {v['id'] for v in invoke('org-list',directory=restored)['items']}=={a,b};checked('consistent_snapshot_restore_with_session_revocation')
    document=dict(schema='sg.saas.cli.acceptance.v1',status='passed',created=datetime.now(timezone.utc).isoformat(),product=identity(ROOT),os=dict(id=os_release['ID'],version_id=os_release['VERSION_ID']),python=platform.python_version(),commands_executed=calls,checks=checks,scope='CLI account/organization block in Debian 13 container/userland; real subprocesses and private SQLite persistence; synthetic disposable data. Not physical-host, OS reboot, SaaS network deployment, GUI, MFA or hardening homologation.')
    output.parent.mkdir(parents=True,exist_ok=True);output.write_text(json.dumps(document,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(dict(status='passed',checks=len(checks),commands_executed=calls,output=str(output))))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True);args=parser.parse_args();run(args.output)
