from pathlib import Path
import json,os,sys,subprocess,shlex
REPO=Path('/workspace/work/publish-ubuntu-20261203'); ROOT=Path(__file__).resolve().parent
sys.path[:0]=[str(REPO/'lab'),str(REPO/'tools'),str(REPO/'sg-module00-controller-agent-v0.1')]
from manage import Lab

def context(kind):
 p=ROOT/kind/'private';p.mkdir(parents=True,exist_ok=True)
 manifest=p/'lab.json'
 if not manifest.exists():
  original=Path('/workspace/work/ubuntu-qualification-20261203')/kind/'private/lab.json'
  config=json.loads(original.read_text());config['vms'][0]['image']=str(ROOT/kind/'disk.qcow2');config['vms'][0]['name']='parity-'+kind
  manifest.write_text(json.dumps(config,indent=2))
 return Lab(manifest)

def prepare(kind):
 subprocess.run([sys.executable,'/workspace/work/ubuntu-qualification-20261203/bench.py',kind,'prepare'],check=True)
 lab=context(kind);vm=lab.config['vms'][0]
 if not Path(vm['image']).exists():
  backing='nbd+unix:///?socket=/workspace/work/ubuntu-qualification-20261203/'+kind+'/checkpoint.sock'
  subprocess.run([lab.config['qemu_img'],'create','-f','qcow2','-F','qcow2','-b',backing,vm['image']],env=lab.environment,check=True)
 return lab,vm

if __name__=='__main__':
 kind,action=sys.argv[1:3]
 if action=='up':
  lab,vm=prepare(kind);lab.up(vm)
 else:
  lab=context(kind);vm=lab.config['vms'][0]
  if action=='down':lab.down(vm)
  elif action=='exec':
   r=lab.ssh(vm,sys.argv[3],check=False,timeout=600);print(r.stdout,end='');print(r.stderr,end='',file=sys.stderr);sys.exit(r.returncode)
 print(json.dumps(dict(kind=kind,running=bool(lab.process(vm)))))
