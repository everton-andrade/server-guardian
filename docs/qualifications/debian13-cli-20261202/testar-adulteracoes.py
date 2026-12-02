"""Reject corruption even when an attacker recomputes the public file checksum index."""
from pathlib import Path
import hashlib,json,runpy,shutil,tempfile
import argparse
p=argparse.ArgumentParser(description=__doc__);p.add_argument('--project-root',required=True,type=Path);p.add_argument('--source',required=True,type=Path);p.add_argument('--output',type=Path);args=p.parse_args()
r=Path(__file__).resolve().parent;out=r;source=args.source.resolve();project=args.project_root.resolve()
verify=runpy.run_path(str(r/'verificar-evidencias.py'))['verify'];rows=[]
def run(name,change,reindex=False,wrong_source=False):
 with tempfile.TemporaryDirectory(prefix='sg-cli-negative-') as tmp:
  evidence=Path(tmp)/'evidencias';shutil.copytree(out/'evidencias',evidence);change(evidence)
  if reindex:
   index={p.relative_to(evidence).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in evidence.rglob('*') if p.is_file() and p.name!='files.json'}
   (evidence/'files.json').write_text(json.dumps(index))
  try:verify(evidence,project,Path(__file__) if wrong_source else source)
  except (ValueError,KeyError,AssertionError) as exc:
   if 'signature_with_recomputed_index' in name:assert 'signature' in str(exc).lower(),str(exc)
   rows.append(dict(test=name,status='passed',rejected=True,reason=str(exc)[:200]))
  else:raise AssertionError('Accepted invalid evidence: '+name)
def mutate_signature(evidence,kind):
 from lab.isolation_report import walk
 for p in evidence.rglob('*.json'):
  if p.name=='files.json':continue
  doc=json.loads(p.read_text())
  for item in walk(doc):
   found=(str(item.get('schema','')).startswith('sg.controls.') if kind=='broker' else 'evidence_manifest_hash' in item and 'request_id' in item)
   if found and 'signature' in item:
    s=item['signature'];item['signature']=('A' if s[0]!='A' else 'B')+s[1:];p.write_text(json.dumps(doc));return
 raise RuntimeError('No signature to corrupt')
def bad_api(e):
 p=next((e/'native').rglob('api/*.json'));d=json.loads(p.read_text());d['checks'][0]['status']='failed';p.write_text(json.dumps(d))
def bad_boot(e):
 p=e/'native/reboots.json';d=json.loads(p.read_text());d[0]['after']=d[0]['before'];p.write_text(json.dumps(d))
run('changed_file_bytes',lambda e:(e/'profile.json').write_text('{}'))
# Import the original verifier modules through a successful initial invocation.
verify(out/'evidencias',project,source)
run('broker_signature_with_recomputed_index',lambda e:mutate_signature(e,'broker'),True)
run('agent_signature_with_recomputed_index',lambda e:mutate_signature(e,'agent'),True)
run('failed_api_with_recomputed_index',bad_api,True)
run('same_boot_with_recomputed_index',bad_boot,True)
run('wrong_source_archive',lambda e:None,wrong_source=True)
result=dict(status='passed',tests=rows);
if args.output:args.output.write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
