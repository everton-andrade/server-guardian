"""Pinned upstream AMLSim graph stage in a separate legacy dependency process."""
import csv
import hashlib
import json
import os
import shutil
from pathlib import Path
import subprocess
from .storage import outside,write

REVISION='7338a4bcb1af9bcfea2201ad7daccfe2a4d569ca'
BRIDGE='''import sys,runpy,fractions,math
from importlib.metadata import version
if version("networkx")!="1.11" or version("numpy")!="1.26.4":raise RuntimeError("Use pinned AMLSim dependencies in a separate Python 3.12 environment")
# NetworkX 1.11 expects fractions.gcd, removed from modern Python.
# This bridge is local to the third-party child, never the Guardian process.
fractions.gcd=math.gcd
root,config=sys.argv[1:]
sys.path.insert(0,root+'/scripts')
sys.argv=[root+'/scripts/transaction_graph_generator.py',config]
runpy.run_path(sys.argv[0],run_name='__main__')
'''


def graph(repository,python,output,seed=42):
    if type(seed) is not int or not 0<=seed<=2**32-1:raise ValueError('Unsigned seed required')
    repo=Path(repository).resolve();python=Path(python).absolute()
    revision=subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip()
    if revision!=REVISION or subprocess.check_output(['git','status','--porcelain','--untracked-files=all'],cwd=repo,text=True).strip():raise ValueError('Use the pinned, unmodified IBM/AMLSim revision')
    if not python.is_file():raise ValueError('Separate AMLSim Python environment required')
    output=outside(output);output.mkdir(parents=True,mode=0o700)
    config=json.loads((repo/'conf.json').read_text());config['general'].update(random_seed=seed,simulation_name='guardian-bank',total_steps=180)
    parameters=output/'params';shutil.copytree(repo/'paramFiles/100',parameters)
    # The upstream 100-account sample has a 389-row degree distribution.
    # Supply a bounded normal-only fixture rather than modifying upstream code.
    (parameters/'degree.csv').write_text('Count,In-degree,Out-degree\n100,2,2\n')
    (parameters/'normalModels.csv').write_text('count,type,schedule_id,min_accounts,max_accounts,min_period,max_period,bank_id\n10,single,2,1,1,5,20,bank\n')
    (parameters/'alertPatterns.csv').write_text('count,type,schedule_id,min_accounts,max_accounts,min_amount,max_amount,min_period,max_period,bank_id,is_sar\n')
    config['input']['directory']=str(parameters)
    config['graph_generator']['degree_threshold']=2
    config['temporal']['directory']=str(output/'graph')
    config['output']['directory']=str(output/'java-output')
    write(output/'conf.json',config)
    environment={**os.environ,'PYTHONHASHSEED':str(seed)}
    with (output/'upstream.log').open('w') as log:
        process=subprocess.run([str(python),'-c',BRIDGE,str(repo),str(output/'conf.json')],cwd=output,env=environment,stdout=log,stderr=subprocess.STDOUT,timeout=120)
    if process.returncode:
        write(output/'result.json',dict(status='failed',stage='amlsim_python_graph',revision=revision,java_simulation=False))
        raise RuntimeError('AMLSim graph failed; inspect upstream.log')
    graphroot=output/'graph/guardian-bank'
    def rows(name):
        with (graphroot/name).open() as stream:return list(csv.DictReader(stream))
    accounts=rows('accounts.csv');transactions=rows('transactions.csv');ids={r['ACCOUNT_ID'] for r in accounts}
    if not accounts or not transactions or any(r['src'] not in ids or r['dst'] not in ids for r in transactions):raise ValueError('AMLSim graph references are invalid')
    result=dict(schema='sg.lab.amlsim.result.v1',status='graph_generated',synthetic=True,parameter_profile='guardian-small-normal-v1',revision=revision,seed=seed,accounts=len(accounts),edges=len(transactions),files={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(graphroot.glob('*.csv'))},java_simulation=False,
                scope='Real upstream Python graph generation. Edges are topology, not executed transfers or ledger entries. Java event simulation, AML efficacy and customer banking compatibility not qualified.')
    write(output/'result.json',result)
    for path in output.rglob('*'):
        if path.is_file():path.chmod(0o600)
    return result
