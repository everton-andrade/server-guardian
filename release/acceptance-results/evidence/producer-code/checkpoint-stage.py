"""One bounded native phase; actual broker, guest boot IDs and application checks."""
from pathlib import Path
import json, sys, time, subprocess
sys.path.insert(0,str(Path(__file__).parent))
from native import context, REPO, ROOT
sys.path[:0]=[str(REPO/'lab'),str(REPO/'tools'),str(REPO/'sg-module00-controller-agent-v0.1')]
from fresh_install_acceptance import command, send
from isolated_controls import Matrix

stage=int(sys.argv[1]);lab=context('desktop');vm=lab.config['vms'][0];out=ROOT/'desktop/reports'
python='/home/tester/guardian-controller/current/venv/bin/python';guest='/home/tester/parity-cycle-driver.py'
send(lab,vm,(ROOT/'guest-cycle.py').read_bytes(),'cat > '+guest)
product=json.loads((ROOT/'candidate-identity.json').read_text())
for role in ('controller','agent'):
    home='/home/tester/guardian-controller' if role=='controller' else '/home/tester/guardian'
    value=json.loads(command(lab,vm,home+'/current/venv/bin/python '+home+'/current/src/guardian-version.py',timeout=90))
    assert value==product
    (out/('stage-'+str(stage)+'-'+role+'-version.json')).write_text(json.dumps(value,indent=2))

def phase(name):
    value=json.loads(command(lab,vm,python+' '+guest+' '+name,timeout=300))
    (out/('cycle-'+name+'.json')).write_text(json.dumps(value,indent=2))
    print('desktop',name,'passed',flush=True);return value

def api(label):
    deadline=time.monotonic()+180;attempts=[]
    while True:
        result=lab.ssh(vm,'curl --fail --max-time 5 -s http://127.0.0.1:18766/health/live',check=False,timeout=15)
        attempts.append(dict(returncode=result.returncode))
        if result.returncode==0:health=json.loads(result.stdout);break
        if time.monotonic()>deadline:raise RuntimeError('Provider readiness deadline; no acceptance executed')
        time.sleep(2)
    (out/('provider-startup-'+label+'.json')).write_text(json.dumps(dict(attempts=attempts,readiness_only=True,payment_timeout_unchanged=True)))
    (out/('provider-ready-'+label+'.json')).write_text(json.dumps(health))
    Matrix.__new__(Matrix).api(dict(lab=lab,vm=vm,public=out),label)

boot=command(lab,vm,'cat /proc/sys/kernel/random/boot_id').strip()
if stage>1:
    previous=json.loads((ROOT/'desktop/checkpoint.json').read_text())
    assert previous['completed_stage']==stage-1 and previous['boot_id']!=boot
    name={2:'current',3:'restored',4:'final'}[stage]
    (out/('reboot-'+name+'.json')).write_text(json.dumps(dict(before=previous['boot_id'],after=boot,method='Real guest poweroff, durable cold checkpoint, new QEMU boot'),indent=2))

from gui import check
if stage==1:
    # Reset only the laboratory driver's progress; broker journals, nonces and backups stay untouched.
    command(lab,vm,'if test -f /home/tester/parity-cycle.json; then cp /home/tester/parity-cycle.json /home/tester/parity-cycle-before-checkpointed-campaign.json; rm /home/tester/parity-cycle.json; fi')
    api('parity-baseline');phase('inventory');api('parity-initial');check('desktop','parity_initial')
elif stage==2:
    phase('old-persistent');api('parity-persistent');phase('rollback')
elif stage==3:
    phase('restored');api('parity-restored');check('desktop','parity_restored');phase('apply')
elif stage==4:
    final=phase('final');api('parity-final');check('desktop','parity_final')
    subprocess.run([sys.executable,str(ROOT/'authorization.py'),'desktop'],check=True)
    (out/'cycle-completed.json').write_text(json.dumps(dict(status='passed_native_control_cycle',controls=5,reboots=3,boot_ids=final['boot_ids'],api_sql_checks=sum(len(json.loads(p.read_text())['checks']) for p in (out/'api').glob('parity-*.json')),runtime=product,method='Four independently checkpointed power cycles'),indent=2))
else:raise ValueError('Unknown native phase')
(out/('native-stage-'+str(stage)+'.json')).write_text(json.dumps(dict(status='passed',stage=stage,boot_id=boot),indent=2))
print('Native bounded stage',stage,'passed; cold archival required before committing progress',flush=True)
