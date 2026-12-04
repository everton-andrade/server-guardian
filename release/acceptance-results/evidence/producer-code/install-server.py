from pathlib import Path
import sys,json,shlex,hashlib
sys.path.insert(0,str(Path(__file__).parent));from native import context,REPO,ROOT
sys.path.insert(0,str(REPO/'lab'));from fresh_install_acceptance import command,send
kind=sys.argv[1] if len(sys.argv)>1 else 'server';lab=context(kind);vm=lab.config['vms'][0];out=ROOT/kind/'reports';out.mkdir(parents=True,exist_ok=True);src='/home/tester/parity-source/server-guardian';archive=REPO/'release/artifacts/server-guardian-sg-base-20261203-parity1.zip'
identity_probe="""import json,hashlib;from pathlib import Path
roots=[Path('/home/tester/controller-local-case/controller'),Path('/var/lib/server-guardian-hardlinks'),Path('/home/tester/agent-state'),Path('/home/tester/controller-state')]
r={}
for root in roots:
 for p in root.rglob('*'):
  if p.is_file() and p.name in ['private.key','identity.json','policy.json','controller.json']:
   r[str(p)]=hashlib.sha256(p.read_bytes()).hexdigest()
print(json.dumps(r))"""
before=json.loads(command(lab,vm,'sudo python3 -c '+shlex.quote(identity_probe)))
send(lab,vm,archive.read_bytes(),'cat > /home/tester/parity-source.zip')
command(lab,vm,'python3 -m zipfile -e /home/tester/parity-source.zip /home/tester/parity-source',timeout=180)
check=json.loads(command(lab,vm,'python3 '+src+'/guardian-setup.py check --json'))
assert check['ready'];(out/'setup-check.json').write_text(json.dumps(check,indent=2))
install=command(lab,vm,'python3 '+src+'/guardian-setup.py install --confirm',timeout=180)
(out/'setup-install.txt').write_text(install)
version=json.loads(command(lab,vm,'/opt/server-guardian-hardlinks/sg-controls version'))
expected=json.loads((ROOT/'candidate-identity.json').read_text());assert version==expected,(version,expected)
(out/'installed-broker-version.json').write_text(json.dumps(version,indent=2))
health=command(lab,vm,'sudo /opt/server-guardian-hardlinks/sg-migrate --help');assert 'plan' in health
wheels='/home/tester/sg-desktop-update/wheels' if kind=='desktop' else '/home/tester/wheels'
for role,prefix in [('controller','guardian-controller'),('agent','guardian')]:
 cmd='python3 '+src+'/guardian-install.py --prefix /home/tester/'+prefix
 record=json.loads(command(lab,vm,cmd+' install --source '+src+' --role '+role+' --wheelhouse '+wheels,timeout=600))
 (out/('install-'+role+'.json')).write_text(json.dumps(record,indent=2))
 installed=json.loads(command(lab,vm,'python3 /home/tester/'+prefix+'/current/src/guardian-version.py'))
 assert installed==expected,(role,installed,expected)
 old=json.loads(command(lab,vm,cmd+' rollback',timeout=180));assert old['state_restored'] is False
 (out/('program-rollback-'+role+'.json')).write_text(json.dumps(old,indent=2))
 record=json.loads(command(lab,vm,cmd+' install --source '+src+' --role '+role+' --wheelhouse '+wheels,timeout=600))
 (out/('reinstall-'+role+'.json')).write_text(json.dumps(record,indent=2))
after=json.loads(command(lab,vm,'sudo python3 -c '+shlex.quote(identity_probe)));assert before==after
(out/'identities-preserved.json').write_text(json.dumps(dict(status='passed',identity_file_hashes=after),indent=2))
(out/'install-completed.json').write_text(json.dumps(dict(status='passed_native_install_update_rollback',roles=2,broker_version=expected,package_sha256=hashlib.sha256(archive.read_bytes()).hexdigest()),indent=2))
print('Native install, same version in both roles, program rollback/reupdate and identity preservation passed',flush=True)
