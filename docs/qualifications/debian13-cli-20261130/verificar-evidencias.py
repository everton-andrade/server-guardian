#!/usr/bin/env python3
"""Offline hash/signature verification; native execution must be repeated separately."""
import argparse,hashlib,json,sys
from pathlib import Path

def verify(root,project):
 sys.path[:0]=[str(project),str(project/'tools'),str(project/'sg-module00-controller-agent-v0.1')]
 from server_guardian_core.models import ResponseEnvelope
 from server_guardian_core.canonical import canonical_json
 from sg00.identity import verify as signature_valid
 from sg00.evidence_chain import check
 manifest=json.loads((root/'manifest.json').read_text())
 for name,digest in manifest['files'].items():
  path=root/name
  if Path(name).is_absolute() or '..' in Path(name).parts or path.is_symlink() or not path.resolve().is_relative_to(root.resolve()):raise ValueError('Unsafe path')
  if hashlib.sha256(path.read_bytes()).hexdigest()!=digest:raise ValueError('Evidence hash mismatch: '+name)
 for name in ['native-cli.json','enabled-check.json','disabled-check.json','user-services.json','api-sql.json','code-rollback.json']:
  if json.loads((root/name).read_text())['status']!='passed':raise ValueError('Incomplete native acceptance: '+name)
 checks=json.loads((root/'native-cli.json').read_text())['records']
 if not checks or any(c['status']!='passed' for c in checks):raise ValueError('CLI check not passed')
 for name in ['enabled-reboot.json','disabled-reboot.json']:
  value=json.loads((root/name).read_text())
  if not value['before'] or value['before']==value['after']:raise ValueError('Distinct boot IDs required')
 evidence=json.loads((root/'signed-audits.json').read_text());pin=evidence['agent_public']
 for raw in evidence['responses']:
  response=ResponseEnvelope.model_validate_json(json.dumps(raw),strict=True)
  if str(response.server_id)!=pin['id'] or not signature_valid(canonical_json(response,omit_signature=True),response.signature,pin):raise ValueError('Invalid Agent signature')
  result=raw['result'];check(result['evidence_manifest'],raw['evidence_manifest_hash'],result['inventory'],raw['request_id'],raw['server_id'],pin)
 return dict(status='passed',files=len(manifest['files']),verified_agent_responses=len(evidence['responses']),scope='Offline integrity/signature checks using the supplied public pin; not a replay of native tests or independent identity certification.')
if __name__=='__main__':
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('evidence',type=Path);parser.add_argument('--project-root',required=True,type=Path);args=parser.parse_args();print(json.dumps(verify(args.evidence,args.project_root),indent=2))
