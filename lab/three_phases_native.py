"""Native integrity and audit checks with a single synthetic canary."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time
from uuid import uuid4

ROOT=Path('/var/lib/guardian-three-phases')
CANARY=ROOT/'canary'
AIDE=ROOT/'aide.conf'
RULE=Path('/etc/audit/rules.d/81-guardian-three-phases.rules')


def proc(*args, timeout=90):
    return subprocess.run(args,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=timeout)


def prepare():
    CANARY.mkdir(mode=0o700)
    (CANARY/'config').write_text('reference\n')
    if shutil.which('auditctl'):
        with RULE.open('x') as f:f.write(f'-w {CANARY} -p wa -k guardian_canary\n')
    if shutil.which('aide'):
        AIDE.write_text(f'database_in=file:{ROOT}/aide.db\ndatabase_out=file:{ROOT}/aide.db\nreport_url=stdout\n{CANARY} p+i+n+u+g+s+sha256\n')
        result=proc('aide','--config',str(AIDE),'--init')
        return {'aide_baseline':result.returncode==0,'diagnostic':result.stdout[-500:]}
    return {'aide_baseline':False}


def verify():
    result={}
    if shutil.which('debsums'):
        p=proc('debsums','-s','coreutils')
        result['debsums_coreutils']={'passed':p.returncode==0,'output':p.stdout[-450:]}
    if shutil.which('lastcomm'):
        proc('/usr/bin/true')
        p=proc('lastcomm','true')
        result['accounting']={'passed':p.returncode==0 and 'true' in p.stdout}
    if shutil.which('sar'):
        p=proc('sar','1','1')
        result['sysstat']={'passed':p.returncode==0 and 'CPU' in p.stdout}
    if shutil.which('ausearch'):
        sample=CANARY/('test-'+uuid4().hex)
        start=time.monotonic_ns()
        sample.touch();sample.unlink()
        for _ in range(25):
            p=proc('ausearch','--input','/var/log/audit/audit.log','-k','guardian_canary','-f',str(sample),'--start','recent')
            if p.returncode==0 and sample.name in p.stdout:break
            time.sleep(.2)
        seen=p.returncode==0 and sample.name in p.stdout
        result['kernel_audit']={'recorded':seen,'lost':next((s.split()[-1] for s in proc('auditctl','-s').stdout.splitlines() if s.startswith('lost ')),None),'ms':round((time.monotonic_ns()-start)/1e6,2) if seen else None}
    if (ROOT/'aide.db').exists():
        path=CANARY/'config'
        original=path.read_bytes()
        clean=proc('aide','--config',str(AIDE),'--check')
        start=time.monotonic_ns()
        try:
            path.write_text('controlled modification\n')
            diff=proc('aide','--config',str(AIDE),'--check')
            ms=round((time.monotonic_ns()-start)/1e6,2)
        finally:path.write_bytes(original)
        restored=proc('aide','--config',str(AIDE),'--check')
        result['aide']={'clean':clean.returncode==0,'detected':bool(diff.returncode==4 and str(path) in diff.stdout),
                        'ms_on_demand':ms,'restored':restored.returncode==0}
    return result


def undo():
    if RULE.exists():
        expected=f'-w {CANARY} -p wa -k guardian_canary\n'
        if RULE.read_text()!=expected:raise RuntimeError('Audit rule drift')
        RULE.unlink()
    return {'removed_lab_rule':not RULE.exists()}


if __name__=='__main__':
    print(json.dumps({'prepare':prepare,'verify':verify,'undo':undo}[sys.argv[1]]()))
