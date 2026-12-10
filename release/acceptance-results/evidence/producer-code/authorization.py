from pathlib import Path
import json,sys
sys.path.insert(0,str(Path(__file__).parent));from native import context,REPO,ROOT
sys.path.insert(0,str(REPO/'lab'));from fresh_install_acceptance import command,send
kind=sys.argv[1]
if kind=='debian-desktop':
 import runpy
 runpy.run_path(str(ROOT/'authorization-gui.py'));raise SystemExit(0)
lab=context(kind);vm=lab.config['vms'][0];out=ROOT/kind/'reports'
diagnosis=json.loads(command(lab,vm,'/home/tester/guardian-controller/current/venv/bin/python /home/tester/guardian-controller/current/src/guardian.py --json',timeout=90));(out/'diagnosis.json').write_text(json.dumps(diagnosis,indent=2))
send(lab,vm,(ROOT/'guest-authorization.py').read_bytes(),'cat > /home/tester/parity-authorization.py')
record=json.loads(command(lab,vm,'/home/tester/guardian-controller/current/venv/bin/python /home/tester/parity-authorization.py',timeout=360));assert record['status']=='passed_native_authorization';(out/'authorization.json').write_text(json.dumps(record,indent=2));print(kind,'native signatures, broker replay, resigned old nonce and Agent replay rejected',flush=True)
