"""Lab-only lifecycle driver; all writes use the installed signed broker."""
from pathlib import Path
import json,sqlite3,subprocess,sys
from uuid import uuid4
src=Path('/home/tester/guardian-controller/current/src');sys.path[:0]=[str(src/'tools'),str(src/'sg-module00-controller-agent-v0.1')]
from controls_cli import remote
from control_catalog import load,Catalog
from control_broker import parse_binding
base=Path('/home/tester/controller-local-case');pin=json.loads((base/'broker-pin.json').read_text());store=Path('/home/tester/parity-cycle.json');action=sys.argv[1]
def rows():
 code="import sqlite3,json; c=sqlite3.connect('file:/var/lib/server-guardian-hardlinks/changes.sqlite3?mode=ro',uri=True); c.row_factory=sqlite3.Row; print(json.dumps([dict(r) for r in c.execute(\"SELECT * FROM control_changes WHERE phase='applied'\")]))"
 return json.loads(subprocess.check_output(['sudo','-n','python3','-c',code],text=True))
def call(row,op):
 c=load(json.loads(row['declaration']));_,_,_,plan,expected=parse_binding(row['binding'])
 return remote(None,base/'controller',pin,c,row['id'],op,plan,int(expected))
def save(data):store.write_text(json.dumps(data));store.chmod(0o600)
if action=='inventory':
 if store.exists():raise RuntimeError('Existing cycle must be resumed, not replaced')
 initial=[]
 for c in Catalog().controls:
  owners=rows()
  if not any(json.loads(r['declaration'])['control_id']==c.id for r in owners):
   tx=str(uuid4());expected=int(Path('/proc/sys/'+c.parameter.replace('.','/')).read_text())
   initial.append(remote(None,base/'controller',pin,c,tx,'status','e'*64,expected))
   initial.append(remote(None,base/'controller',pin,c,tx,'apply','e'*64,expected))
 data=dict(old=rows(),new=[],boot_ids=[],initial_receipts=initial);assert len(data['old'])==5
 assert all(json.loads(r['declaration'])['version']=='1.2.0' for r in data['old'])
 save(data)
else:data=json.loads(store.read_text())
boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip()
if boot not in data['boot_ids']:data['boot_ids'].append(boot);save(data)
receipts=list(data.get('initial_receipts',[])) if action=='inventory' else []
if action in ['inventory','old-persistent','rollback','restored']:
 for row in data['old']:
  r=call(row,'rollback' if action=='rollback' else 'status');receipts.append(r)
  if action=='old-persistent':assert r['result']['persistence']['verified_after_reboot'] is True
  if action=='restored':assert r['result']['phase']=='restored' and r['result']['persistence']['restoration_verified_after_reboot'] is True,(r['control']['control_id'],r['result'])
elif action=='apply':
 for c in Catalog().controls:
  existing=[r for r in data['new'] if r['control']==c.id]
  if existing:row=existing[0]
  else:
   row=dict(control=c.id,tx=str(uuid4()),plan='f'*64,expected=int(Path('/proc/sys/'+c.parameter.replace('.','/')).read_text()));data['new'].append(row);save(data)
  receipts.append(remote(None,base/'controller',pin,c,row['tx'],'status',row['plan'],row['expected']))
  r=remote(None,base/'controller',pin,c,row['tx'],'apply',row['plan'],row['expected']);receipts.append(r);assert r['result']['value_after']==c.desired
elif action=='final':
 for row in data['new']:
  c=Catalog().lookup(row['control']);r=remote(None,base/'controller',pin,c,row['tx'],'status',row['plan'],row['expected']);receipts.append(r);assert r['result']['persistence']['verified_after_reboot'] is True
else:raise RuntimeError('Unknown lifecycle action')
print(json.dumps(dict(status='passed',phase=action,boot_id=boot,boot_ids=data['boot_ids'],receipts=receipts)))
