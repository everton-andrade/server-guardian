from pathlib import Path
import sys,runpy,json,subprocess,shlex
from datetime import datetime,timezone,timedelta
from uuid import uuid4
sys.path.insert(0,str(Path(__file__).parent));from native import ROOT,REPO
sys.path[:0]=[str(REPO/'lab'),str(REPO/'tools'),str(REPO/'sg-module00-controller-agent-v0.1')]
from fresh_install_acceptance import command,send
from control_broker import request_new,verify_receipt,DOMAIN
from control_catalog import Catalog
from p2_signed_policy import canonical
from sg00.identity import read_public,sign
context=runpy.run_path(str(ROOT/'gui-broker.py'));lab,vm,state,pin,cfg=[context[k] for k in ('lab','vm','state','pin','cfg')];out=ROOT/'debian-desktop/reports'
request=request_new(state,pin,Catalog().lookup('SG-03-KPTR'),str(uuid4()),'status','0'*64)
def broker(body):
 args=['ssh','-F',cfg['ssh_config'],'-T','-o','StrictHostKeyChecking=yes','-o','GlobalKnownHostsFile=/dev/null','-o','UserKnownHostsFile='+cfg['known_hosts'],'-o','BatchMode=yes','default','sudo -n /opt/server-guardian-hardlinks/sg-controls broker']
 return subprocess.run(args,input=json.dumps(body).encode(),capture_output=True,timeout=60)
valid=broker(request);assert valid.returncode==0,valid.stderr.decode();receipt=json.loads(valid.stdout);public=read_public(state/'identity.json','controller');verify_receipt(receipt,pin,public,request)
assert broker(request).returncode!=0
fresh=dict(request);fresh.pop('signature');now=datetime.now(timezone.utc);fresh.update(request_id=str(uuid4()),issued_at=now.isoformat(),expires_at=(now+timedelta(seconds=90)).isoformat());fresh['signature']=sign(DOMAIN+canonical(fresh),state);assert broker(fresh).returncode!=0
assert broker(dict(request,nonce='1'*48)).returncode!=0
old=(ROOT/'guest-authorization.py').read_text();head=old[:old.index("base=Path('/home/tester/controller-local-case')")];tail=old[old.index('# An isolated, explicitly enrolled Agent'):];tail=tail[:tail.index('print(json.dumps(')]
code=head+"base=Path('/home/tester/controller-local-case');state=base/'controller'\n"+tail+"print(json.dumps(dict(agent_replay_rejected=True,agent_controller_public=read_public(state/'identity.json','controller'),agent_public=agent,agent_request=audit.model_dump(mode='json'),signed_agent_response=response)))\n"
send(lab,vm,code.encode(),'cat > /home/tester/parity-agent-authorization.py')
agent=json.loads(command(lab,vm,'/home/tester/guardian-controller/current/venv/bin/python /home/tester/parity-agent-authorization.py',timeout=240))
report=dict(status='passed_native_authorization',broker_replay_rejected=True,broker_resigned_nonce_rejected=True,tampered_signature_rejected=True,broker_pin=pin,controller_public=public,broker_receipt=receipt,**agent,scope='Original enrolled external Controller for privileged broker; existing installed local GUI Controller for read-only Agent. No private keys copied or enrollment changed.')
(out/'authorization.json').write_text(json.dumps(report,indent=2))
diagnosis=json.loads(command(lab,vm,'/home/tester/guardian-controller/current/venv/bin/python /home/tester/guardian-controller/current/src/guardian.py --json',timeout=90));(out/'diagnosis.json').write_text(json.dumps(diagnosis,indent=2))
print('debian-desktop broker/Agent signatures and replay protection verified in their preserved authorization domains',flush=True)
