import json,subprocess,sys,zipfile,tempfile,hashlib,time
from pathlib import Path
ROOT=Path('/workspace/work/publish-ubuntu-20261203')
OUT=Path('/workspace/work/holding-refactor-20261210')
checks=[]
def run(command,**kw):
    result=subprocess.run(list(map(str,command)),capture_output=True,text=True,timeout=120,**kw)
    if result.returncode:
        print(result.stdout[-5000:]+result.stderr[-5000:],flush=True)
        raise RuntimeError('Command failed: '+str(command[:3]))
    return result.stdout
with tempfile.TemporaryDirectory(prefix='holding-install-',dir=OUT) as tmp:
    tmp=Path(tmp)
    for name,archive in [('old',Path('/workspace/output/server-guardian-treinamento-dev7/server-guardian-0.4.0-dev.7.zip')),('new',OUT/'candidate-v2.zip')]:
        with zipfile.ZipFile(archive) as z:z.extractall(tmp/name)
    sources={n:next((tmp/n).glob('*/release-manifest.json')).parent for n in ('old','new')}
    def install(name,role):
        data=json.loads(run([sys.executable,ROOT/'guardian-install.py','--prefix',tmp/role,'install','--source',sources[name],'--role',role,'--wheelhouse','/workspace/work/api-wheelhouse']))
        assert data['status'] in ('activated','already_installed')
        checks.append(role+'_'+name+'_install');print(checks[-1],flush=True)
    def py(role):return tmp/role/'current/venv/bin/python'
    def script(role):return tmp/role/'current/src'
    for role in ('controller','agent'):install('old',role)
    cs=tmp/'controller/state';ast=tmp/'agent/state'
    run([py('controller'),'-m','sg00.provision','controller-init','--state',cs])
    run([py('agent'),'-m','sg00.provision','agent-init','--state',ast,'--controller-public',cs/'identity.json'])
    audit_code="""import sys,subprocess
from pathlib import Path
from sg00.identity import read_public
from sg00.security import request_new,verify_response
from server_guardian_core.canonical import canonical_json
c,a,p=map(Path,sys.argv[1:]);public=read_public(a/'identity.json','agent');r=request_new(c,public)
x=subprocess.run([str(p),'-m','sg00.agent','--state',str(a)],input=canonical_json(r),capture_output=True,check=True)
assert verify_response(x.stdout.strip(),r,public)['status']=='success'
"""
    def audit(stage):run([py('controller'),'-c',audit_code,cs,ast,py('agent')]);checks.append('signed_audit_'+stage)
    def hashes():return {str(p.relative_to(tmp)):hashlib.sha256(p.read_bytes()).hexdigest() for d in (cs,ast) for p in d.rglob('*') if p.is_file()}
    audit('old');before=hashes()
    for role in ('controller','agent'):install('new',role)
    assert hashes()==before;checks.append('update_preserves_identity_and_state_exactly')
    for role in ('controller','agent'):
        result=json.loads(run([py(role),script(role)/'guardian-holding.py','check']))
        assert result['status']=='passed'
        run([py(role),'-m','companies.platform','saas','--help'],cwd=script(role))
        checks.append(role+'_installed_four_companies')
    audit('new');before=hashes()
    for role in ('controller','agent'):
        result=json.loads(run([sys.executable,ROOT/'guardian-install.py','--prefix',tmp/role,'rollback']))
        assert result['status']=='previous_code_activated'
    assert hashes()==before;checks.append('rollback_preserves_identity_and_state_exactly');audit('rollback_old')
    for role in ('controller','agent'):install('new',role)
    audit('reactivated_new')
report=dict(schema='sg.holding.installer.acceptance.v1',status='passed',checks=checks,scope='Actual offline installer, isolated Controller/Agent prefixes, dev7 to dev8 source update and rollback, signed audits. No SSH, root hardening, VM, OS reboot or native desktop certification.')
(OUT/'installer.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(dict(status='passed',checks=len(checks))),flush=True)
