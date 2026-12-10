"""Use the existing enrolled lab Controller; never copy keys or replace enrollment."""
from pathlib import Path
import json,sys,shlex
sys.path.insert(0,str(Path(__file__).parent));from native import context,ROOT,REPO
sys.path[:0]=[str(REPO/'lab'),str(REPO/'tools'),str(REPO/'sg-module00-controller-agent-v0.1')]
from fresh_install_acceptance import command
from controls_cli import remote
from control_catalog import Catalog,load
from control_broker import parse_binding
from uuid import uuid4
lab=context('debian-desktop');vm=lab.config['vms'][0];private=ROOT/'debian-desktop/private';file=private/'control-cycle.json'
original=Path('/workspace/work/debian13-desktop-unified-20261202/cases/native/private/debian13-step2/group.json');cfg=next(iter(json.loads(original.read_text())['hardening'].values()));state=Path(cfg['controller_state']);pin=json.loads(Path(cfg['broker_pin']).read_text())

def rows():
 code="import sqlite3,json;c=sqlite3.connect('file:/var/lib/server-guardian-hardlinks/changes.sqlite3?mode=ro',uri=True);c.row_factory=sqlite3.Row;print(json.dumps([dict(r) for r in c.execute(\"SELECT * FROM control_changes WHERE phase='applied'\")]))"
 return json.loads(command(lab,vm,'sudo python3 -c '+shlex.quote(code)))
def call(row,action):
 control=load(json.loads(row['declaration']));_,_,_,plan,expected=parse_binding(row['binding'])
 return remote(cfg,state,pin,control,row['id'],action,plan,int(expected))
def save(data):file.write_text(json.dumps(data));file.chmod(0o600)
def phase(action):
 if action=='inventory':
  if file.exists():raise RuntimeError('Existing ownership scenario; resume, do not replace')
  initial=[]
  for control in Catalog().controls:
   if not any(json.loads(r['declaration'])['control_id']==control.id for r in rows()):
    tx=str(uuid4());expected=int(command(lab,vm,'cat /proc/sys/'+control.parameter.replace('.','/')).strip())
    initial.append(remote(cfg,state,pin,control,tx,'status','e'*64,expected));initial.append(remote(cfg,state,pin,control,tx,'apply','e'*64,expected))
  data=dict(old=rows(),new=[],boot_ids=[],initial_receipts=initial);assert len(data['old'])==5;save(data)
 else:data=json.loads(file.read_text())
 boot=command(lab,vm,'cat /proc/sys/kernel/random/boot_id').strip()
 if boot not in data['boot_ids']:data['boot_ids'].append(boot);save(data)
 receipts=list(data.get('initial_receipts',[])) if action=='inventory' else []
 if action in ('inventory','old-persistent','rollback','restored'):
  for row in data['old']:
   r=call(row,'rollback' if action=='rollback' else 'status');receipts.append(r)
   if action=='old-persistent':assert r['result']['persistence']['verified_after_reboot'] is True
   if action=='restored':assert r['result']['phase']=='restored' and r['result']['persistence']['restoration_verified_after_reboot'] is True
 elif action in ('apply','final'):
  for control in Catalog().controls:
   existing=[r for r in data['new'] if r['control']==control.id]
   if existing:row=existing[0]
   else:
    assert action=='apply';row=dict(control=control.id,tx=str(uuid4()),plan='f'*64,expected=int(command(lab,vm,'cat /proc/sys/'+control.parameter.replace('.','/')).strip()));data['new'].append(row);save(data)
   if action=='apply':receipts.append(remote(cfg,state,pin,control,row['tx'],'status',row['plan'],row['expected']))
   r=remote(cfg,state,pin,control,row['tx'],'apply' if action=='apply' else 'status',row['plan'],row['expected']);receipts.append(r)
   if action=='final':assert r['result']['persistence']['verified_after_reboot'] is True
 else:raise RuntimeError('Unknown lifecycle action')
 return dict(status='passed',phase=action,boot_id=boot,boot_ids=data['boot_ids'],receipts=receipts,scope='Original enrolled lab Controller signs over pinned SSH; installed GUI Controller remains separately enrolled for read-only local audits. No keys copied or enrollment replaced.')
