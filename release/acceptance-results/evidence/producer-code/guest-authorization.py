from pathlib import Path
import json,sys,subprocess
from uuid import uuid4
from datetime import datetime,timezone,timedelta
src=Path('/home/tester/guardian-controller/current/src');sys.path[:0]=[str(src/'tools'),str(src/'sg-module00-controller-agent-v0.1')]
from control_broker import request_new,verify_receipt,DOMAIN
from control_catalog import Catalog
from p2_signed_policy import canonical
from sg00.identity import sign,read_public
from sg00.security import request_new as audit_request,verify_response
from server_guardian_core.canonical import canonical_json
base=Path('/home/tester/controller-local-case');state=base/'controller';pin=json.loads((base/'broker-pin.json').read_text());controller=read_public(state/'identity.json','controller')
request=request_new(state,pin,Catalog().lookup('SG-03-KPTR'),str(uuid4()),'status','0'*64)
def broker(body):return subprocess.run(['sudo','-n','/opt/server-guardian-hardlinks/sg-controls','broker'],input=json.dumps(body).encode(),capture_output=True,timeout=60)
valid=broker(request);assert valid.returncode==0,valid.stderr.decode();receipt=json.loads(valid.stdout);verify_receipt(receipt,pin,controller,request)
assert broker(request).returncode!=0
new=dict(request);new.pop('signature');now=datetime.now(timezone.utc);new.update(request_id=str(uuid4()),issued_at=now.isoformat(),expires_at=(now+timedelta(seconds=90)).isoformat());new['signature']=sign(DOMAIN+canonical(new),state);assert broker(new).returncode!=0
bad=dict(request,nonce='1'*48);assert broker(bad).returncode!=0
# An isolated, explicitly enrolled Agent exercises the installed Agent runtime.
agent_state=Path('/home/tester/parity-authorization/agent');agent_python='/home/tester/guardian/current/venv/bin/python'
if not agent_state.exists():
 subprocess.run([agent_python,'-m','sg00.provision','agent-init','--state',str(agent_state),'--controller-public',str(state/'identity.json')],check=True,capture_output=True)
agent=read_public(agent_state/'identity.json','agent');audit=audit_request(state,agent);payload=canonical_json(audit)+bytes([10]);args=[agent_python,'-m','sg00.agent','--state',str(agent_state)]
reply=subprocess.run(args,input=payload,capture_output=True,timeout=90);assert reply.returncode==0,reply.stderr.decode();response=verify_response(reply.stdout.strip(),audit,agent)
assert subprocess.run(args,input=payload,capture_output=True,timeout=90).returncode!=0
print(json.dumps(dict(status='passed_native_authorization',broker_replay_rejected=True,broker_resigned_nonce_rejected=True,tampered_signature_rejected=True,agent_replay_rejected=True,broker_pin=pin,controller_public=controller,broker_receipt=receipt,agent_public=agent,agent_request=audit.model_dump(mode="json"),signed_agent_response=response)))
