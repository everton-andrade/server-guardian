"""Sequential test tiers. No VMs, reboot, installation or network side effects."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[4]
TIERS={'quick':['quick'],'blocks':['standards','compliance','audit','persistence'],'intense':['full']}


def run(tier,output,*,execute=subprocess.run):
    if tier not in TIERS:raise ValueError('Nível desconhecido')
    output=Path(output).absolute()
    if output.is_symlink() or output.resolve().is_relative_to(ROOT):raise ValueError('Use saída nova fora do código')
    output.mkdir(mode=0o700,parents=True,exist_ok=False);results=[]
    for number,battery in enumerate(TIERS[tier],1):
        target=output/(str(number)+'-'+battery)
        print(f'Iniciando {number}/{len(TIERS[tier])}: {battery}',flush=True)
        # pytest runs sequentially; no xdist, no fail-fast, guards retained by runner.
        command=[sys.executable,str(ROOT/'guardian-test.py'),'--battery',battery,'--output',str(target)]
        try:
            process=execute(command,cwd=ROOT,capture_output=True,text=True)
            summary=json.loads((target/'summary.json').read_text())
            record=dict(battery=battery,exit_code=process.returncode,status=summary['status'],counts=summary['counts'],summary=str(target/'summary.json'))
        except (OSError,ValueError,KeyError) as exc:record=dict(battery=battery,status='error',error=type(exc).__name__)
        results.append(record);print('Finalizado: '+battery+' — '+record['status'],flush=True)
    passed=all(r['status']=='passed' and r.get('exit_code')==0 for r in results)
    result=dict(schema='sg.validation.tiers.v1',tier=tier,status='passed' if passed else 'failed_or_inconclusive',sequential=True,results=results,native_reboot_qualification=False,scope='Local software tests only; real guest reboots recorded separately')
    fd=os.open(output/'tiers.json',os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,'w') as stream:json.dump(result,stream,ensure_ascii=False,indent=2)
    return result


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--tier',choices=TIERS,required=True);parser.add_argument('--output',type=Path,required=True);args=parser.parse_args(argv)
    try:
        result=run(args.tier,args.output);print(json.dumps(result,ensure_ascii=False));return 0 if result['status']=='passed' else 2
    except (ValueError,OSError) as exc:print(type(exc).__name__+': use nível e pasta de saída nova fora do código',file=sys.stderr);return 1
