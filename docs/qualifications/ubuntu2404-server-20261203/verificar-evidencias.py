"""Verify this bounded native qualification; supplied public pins, no certification claim."""
from pathlib import Path
import argparse,hashlib,json,sys
EXPECTED='5988060ae335b2c4543f26082e33a6317bf9087c0009c8ff1bac3af0320f644c'
def walk(value):
 if isinstance(value,dict):
  if value.get('schema')=='sg.controls.receipt.v1':yield value
  else:
   for v in value.values():yield from walk(v)
 elif isinstance(value,list):
  for v in value:yield from walk(v)
def verify(root,source,project):
 index=json.loads((root/'files.json').read_text());actual={p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file() and p.name!='files.json'}
 assert set(index)==actual,'Incomplete evidence coverage'
 for name,sha in index.items():
  p=root/name;assert not Path(name).is_absolute() and '..' not in Path(name).parts and not p.is_symlink()
  assert hashlib.sha256(p.read_bytes()).hexdigest()==sha,'Evidence checksum: '+name
 assert hashlib.sha256(source.read_bytes()).hexdigest()==EXPECTED,'Wrong source'
 def doc(name):return json.loads((root/(name+'.json')).read_text())
 done=doc('completion');assert done['status']=='completed_bounded_scope' and done['source_sha256']==EXPECTED and done['new_security_level_increase']==done['profile'].endswith('desktop')
 inventory=doc('inventory');safe=inventory['safe_controls'];assert safe and len(set(safe))==len(safe)
 boots=doc('reboots');assert len(boots)==4
 for i,b in enumerate(boots):
  assert b['before']!=b['after'],'Reboot must change boot ID'
  if i:assert boots[i-1]['after']==b['before'],'Discontinuous boots'
 for name in ['status-new','status-final']:
  rs=doc(name)['receipts'];assert len(rs)==len(safe)
  assert {r['control']['control_id'] for r in rs}==set(safe)
  for r in rs:assert r['control']['version']=='1.2.0' and r['result']['phase']=='applied' and r['result']['persistence']['verified_after_reboot'] is True
 rs=doc('status-restored')['receipts'];assert len(rs)==len(safe)
 for r in rs:assert r['result']['phase']=='restored' and r['result']['persistence']['restoration_verified_after_reboot'] is True
 initial={r['control']['control_id']:r for r in doc('initial-status-all')['receipts']}
 final={r['control']['control_id']:r for r in doc('status-all')['receipts']}
 for pending in inventory['pending']:
  before=initial[pending['control']];after=final[pending['control']]
  assert before['control']==after['control'] and before['request']['execution_id']==after['request']['execution_id'] and before['request']['parameter']==after['request']['parameter'],'Legacy owner changed without migration'
  assert after['result']['phase']=='applied' and before['result']['backup']==after['result']['backup']
  assert before['result']['persistence']['current_file_sha256']==after['result']['persistence']['current_file_sha256'],'Legacy configuration changed'
 ids={r['request']['execution_id'] for r in doc('status-new')['receipts']};finalids={r['request']['execution_id'] for r in doc('status-final')['receipts']};assert ids.isdisjoint(finalids),'Do not reuse restored transaction for new application'
 for name in ['rollback-old','apply-new','rollback-new','apply-final']:assert doc(name)['status']=='passed'
 for role in ['agent','controller']:
  r=doc('rollback-program-'+role);assert r['status']=='previous_code_activated' and r['state_restored'] is False
 installed=doc('installed-integrity');assert installed['status']=='passed' and len(installed['roles'])==2 and all(r['files']==1323 for r in installed['roles'])
 api=[json.loads(p.read_text()) for p in (root/'api').glob('*.json')];assert len(api)==6
 for r in api:assert r['status']=='passed' and len(r['checks'])==7 and all(c['status']=='passed' for c in r['checks'])
 for p in root.glob('*-identity.json'):
  r=json.loads(p.read_text());assert r['identities_preserved'] is True and r['sqlite_integrity_checks']>=4
 baseline=doc('security-before')
 sys.path[:0]=[str(project),str(project/'tools'),str(project/'sg-module00-controller-agent-v0.1')]
 from copy import deepcopy
 from control_catalog import Catalog
 for p in root.glob('*-security.json'):
  expected=deepcopy(baseline)
  if p.name in ['current-controls-persistent-security.json','final-current-owners-security.json']:
   for name in safe:
    control=Catalog().lookup(name);expected['values'][control.parameter]=str(control.desired)
  assert json.loads(p.read_text())['observed']==expected,'Security drift: '+p.name
 sys.path[:0]=[str(project),str(project/'tools'),str(project/'sg-module00-controller-agent-v0.1')]
 from control_broker import verify_receipt
 pin=doc('broker-pin');controller=doc('controller-public');receipts=[];seen_receipts=set()
 for p in root.rglob('*.json'):
  if p.name!='files.json':
   for r in walk(json.loads(p.read_text())):
    verify_receipt(r,pin,controller);fingerprint=hashlib.sha256(json.dumps(r,sort_keys=True).encode()).hexdigest()
    if fingerprint not in seen_receipts:receipts.append(r);seen_receipts.add(fingerprint)
 assert len(receipts)>=len(safe)*7,'Missing signed operations'
 coverage=[]
 for p in root.glob('*-status.json'):
  for machine in json.loads(p.read_text())['machines']:
   coverage.append(dict(file=p.name,machine=machine['name'],journal=machine['coverage'].get('journal'),files=machine['coverage'].get('files')))
 negatives=doc('authorization-negatives');assert len(negatives['checks'])==4 and all(r['status']=='passed' and r['exit_code']!=0 for r in negatives['checks'])
 assert doc('staged-source-hash')['sha256']==EXPECTED
 assert doc('two-groups')['status']=='passed' and doc('periodic-services')['status']=='passed'
 stopped=doc('stopped-disk');assert stopped['status']=='passed' and stopped['vm_running'] is False and stopped['all_runtime_backings_persistent'] is True
 assert not stopped['qemu_check'].get('check-errors',0) and not stopped['qemu_check'].get('corruptions',0)
 from lab.isolation_report import verify_documents
 agents={a['id']:a for a in doc('agent-identities')}
 _,agent_responses,_=verify_documents([doc('signed-agent-audits')],{pin['server_id']:(pin,controller)},agents);assert agent_responses>=1
 graphical=done['profile'].endswith('desktop')
 if graphical:
  for label in ['q_resumed','q_updated','q_code_rollback','q_current','q_restored','q_final']:
   assert doc(label+'-editor')['status']=='passed'
   desktop=doc(label+'-desktop');assert desktop['status']=='passed_vm_checks'
  assert doc('q_final-browser')['status']=='passed'
  assert doc('audio-validation')['status']=='passed'
 return dict(status='passed',profile=done['profile'],source_sha256=EXPECTED,evidence_files=len(index),native_reboots=4,controls_persistence_and_rollback=len(safe),controls=safe,pending_legacy_controls=inventory['pending'],pending_legacy_controls_preserved=True,broker_receipts=len(receipts),agent_responses=agent_responses,authorization_negative_checks=4,groups=2,agents=1,api_reports=len(api),api_sql_checks=len(api)*7,installed_files_per_role=1323,desktop_phases=6 if graphical else 0,native_browser_checks=1 if graphical else 0,observed_event_coverage=coverage,new_security_level_increase=done['new_security_level_increase'],scope='Saved execution in existing advanced Ubuntu VM, original identity and security baseline retained; tests of non-weakening recovery and current control persistence, not clean ISO, physical hardware, score improvement or complete legacy migration')
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('evidence',type=Path);p.add_argument('--source',type=Path,required=True);p.add_argument('--project',type=Path,required=True);a=p.parse_args();print(json.dumps(verify(a.evidence,a.source,a.project),indent=2))
