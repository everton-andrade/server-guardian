import json
import os
from pathlib import Path
import subprocess
import sys

from tools.saas import SaaS

ROOT=Path(__file__).resolve().parents[2]
PASSWORD='synthetic-cli-test-password'


def invoke(state,*arguments,secret=None,json_mode=True):
    cmd=[sys.executable,str(ROOT/'guardian-saas.py'),'--state',str(state)]
    if json_mode:cmd+=['--json']
    cmd+=arguments
    if secret is not None:cmd+=['--password-stdin']
    result=subprocess.run(cmd,input=secret+'\n' if secret is not None else '',capture_output=True,text=True,cwd=state.parent,env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1'})
    if secret:assert secret not in result.stdout+result.stderr
    return result,json.loads(result.stdout) if json_mode else result.stdout


def initialized(tmp_path):
    state=tmp_path/'state'
    assert invoke(state,'init','--name','owner',secret=PASSWORD)[0].returncode==0
    assert invoke(state,'login','--name','owner',secret=PASSWORD)[0].returncode==0
    return state


def test_cli_real_processes_persist_and_logout(tmp_path):
    state=initialized(tmp_path)
    _,response=invoke(state,'org-create','--name','Cliente real de teste')
    identifier=response['result']['id']
    assert invoke(state,'org-show','--organization',identifier)[1]['result']['name']=='Cliente real de teste'
    token=(state/'session.token').read_text().strip()
    assert (state/'session.token').stat().st_mode & 0o777==0o600
    _,response=invoke(state,'whoami');assert response['result']['role']=='platform_admin'
    assert token not in json.dumps(response)
    assert invoke(state,'logout')[0].returncode==0
    assert not (state/'session.token').exists()
    assert invoke(state,'whoami')[0].returncode==1


def test_cli_existing_session_is_not_overwritten(tmp_path):
    state=initialized(tmp_path);old=(state/'session.token').read_bytes()
    process,response=invoke(state,'login','--name','owner',secret=PASSWORD)
    assert process.returncode==1 and response['error']['code']=='session_file_exists'
    assert (state/'session.token').read_bytes()==old
    with SaaS(state).store.transaction() as db:assert db.execute('SELECT count(*) FROM sessions').fetchone()[0]==1


def test_cli_tenant_login_cannot_read_other_organization(tmp_path):
    state=initialized(tmp_path)
    a=invoke(state,'org-create','--name','Cliente A')[1]['result']['id']
    b=invoke(state,'org-create','--name','Cliente B')[1]['result']['id']
    invoke(state,'user-add','--organization',a,'--name','tenant','--role','admin',secret=PASSWORD)
    invoke(state,'logout');assert invoke(state,'login','--name','tenant','--organization',a,secret=PASSWORD)[0].returncode==0
    assert invoke(state,'org-show','--organization',a)[0].returncode==0
    process,response=invoke(state,'org-show','--organization',b)
    assert process.returncode==1 and response['error']['code']=='not_found_or_forbidden'


def test_cli_recovery_requires_confirmation_and_revokes(tmp_path):
    state=initialized(tmp_path)
    assert invoke(state,'recover-platform','--name','owner',secret=PASSWORD)[0].returncode==1
    assert invoke(state,'recover-platform','--name','owner','--confirm',secret='new-synthetic-password')[0].returncode==0
    assert invoke(state,'whoami')[0].returncode==1
    invoke(state,'logout')
    assert invoke(state,'login','--name','owner',secret=PASSWORD)[0].returncode==1
    assert invoke(state,'login','--name','owner',secret='new-synthetic-password')[0].returncode==0


def test_cli_human_output_and_secret_argument_errors(tmp_path):
    state=initialized(tmp_path)
    process,text=invoke(state,'org-list',json_mode=False)
    assert process.returncode==0 and 'Nenhum registro' in text
    process,response=invoke(state,'login','--name','owner','--password','DO-NOT-ECHO-THIS-SECRET')
    assert process.returncode==2 and response['error']['code']=='invalid_arguments'
    assert 'DO-NOT-ECHO-THIS-SECRET' not in process.stdout+process.stderr


def test_cli_invalid_session_file_is_refused_without_traceback(tmp_path):
    state=initialized(tmp_path);(state/'session.token').write_bytes(b'\xff\xfe')
    process,response=invoke(state,'whoami')
    assert process.returncode==1 and response['error']['code']=='authentication_failed'
    assert 'Traceback' not in process.stderr
