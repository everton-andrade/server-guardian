"""Qualify scheduled integrity checks and accounting, then restore their configuration."""
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
from uuid import uuid4

BASE=Path('/var/lib/guardian-three-phases')
JOURNAL=BASE/'schedule.json'
SOURCE=Path('/opt/guardian-bench/server-guardian')
FILES={'debsums': 'PKGS-7370-COMPAT', 'sysstat':'ACCT-9626'}


def run(*args, check=True):
    return subprocess.run(args,capture_output=True,text=True,check=check,timeout=240)


def settings(step, rollback=False):
    response=run('python3',str(SOURCE/'lab/ubuntu_report_trial.py'),'--lab',step,*(['--rollback'] if rollback else []))
    return json.loads(response.stdout)


def record(j):
    temp=JOURNAL.with_suffix('.tmp')
    temp.write_text(json.dumps(j,indent=2))
    temp.replace(JOURNAL)


def add(path,content,j):
    with path.open('x') as f:f.write(content)
    j['files'][str(path)]=content
    record(j)


def timer(name,command,j):
    system=Path('/etc/systemd/system')
    unit=f'guardian-lab-{name}'
    add(system/(unit+'.service'),f'[Unit]\nDescription=Guardian lab {name}\n[Service]\nType=oneshot\nNice=15\nExecStart={command}\n',j)
    add(system/(unit+'.timer'),f'[Unit]\nDescription=Guardian lab {name} daily\n[Timer]\nOnCalendar=daily\nRandomizedDelaySec=1h\nPersistent=true\n[Install]\nWantedBy=timers.target\n',j)
    j['timers'].append(unit+'.timer');record(j)
    run('systemctl','daemon-reload')
    run('systemctl','enable','--now',unit+'.timer')


def apply():
    if JOURNAL.exists():raise RuntimeError('Schedule trial already started')
    j={'files':{},'timers':[],'settings':[],'checks':{}}
    record(j)
    if Path('/etc/default/debsums').exists():
        settings(FILES['debsums']);j['settings'].append(FILES['debsums']);record(j)
        if run('systemctl','is-active','--quiet','cron',check=False).returncode:
            timer('debsums','/usr/bin/debsums -s',j)
        j['checks']['debsums_sample']=run('debsums','-s','coreutils','openssh-server',check=False).returncode==0
    if Path('/etc/default/sysstat').exists():
        settings(FILES['sysstat']);j['settings'].append(FILES['sysstat']);record(j)
        previous={k:run('systemctl',k,'sysstat-collect.timer',check=False).stdout.strip() for k in ['is-enabled','is-active']}
        j['sysstat_previous']=previous;record(j)
        run('systemctl','enable','--now','sysstat-collect.timer')
        sample=run('systemctl','start','sysstat-collect.service',check=False)
        j['checks']['sysstat_collect']=sample.returncode==0 and bool(list(Path('/var/log/sysstat').glob('sa[0-9]*')))
    if Path('/usr/bin/aide').exists():
        default=Path('/etc/aide/aide.conf')
        j['created_aide_directory']=not default.parent.exists();record(j)
        default.parent.mkdir(exist_ok=True)
        conf=default if not default.exists() else BASE/'critical-aide.conf'
        db=BASE/'critical-aide.db'
        rules=['/etc/passwd$','/etc/group$','/etc/shadow$','/etc/sudoers$','/etc/sudoers.d','/etc/ssh',
               '/opt/server-guardian-hardlinks','/var/lib/guardian-three-phases/canary']
        text=f'database_in=file:{db}\ndatabase_out=file:{db}\nreport_url=stdout\nGuardian = p+i+n+u+g+s+sha256\n'+'\n'.join(r+' Guardian' for r in rules)+'\n'
        add(conf,text,j)
        run('aide','--config',str(conf),'--init')
        clean=run('aide','--config',str(conf),'--check',check=False)
        canary=BASE/'canary/config';original=canary.read_bytes()
        try:
            canary.write_text('controlled-check-'+uuid4().hex)
            event=run('aide','--config',str(conf),'--check',check=False)
        finally:canary.write_bytes(original)
        restored=run('aide','--config',str(conf),'--check',check=False)
        j['checks']['aide_critical']={'baseline_clean':clean.returncode==0,'controlled_change_detected':event.returncode==4 and str(canary) in event.stdout,
                                      'restored_clean':restored.returncode==0,'scope':rules}
        timer('integrity',f'/usr/bin/aide --config {conf} --check',j)
    path=Path('/etc/ssh/sshd_config')
    if not path.is_symlink() and path.is_file() and 'system.posix_acl_access' not in os.listxattr(path):
        info=path.stat(); mode=stat.S_IMODE(info.st_mode)
        j['sshd']={'inode':info.st_ino,'before':mode,'after':mode & 0o600};record(j)
        path.chmod(mode & 0o600)
        run('/usr/sbin/sshd','-t')
    record(j)
    return {'timers':j['timers'],'settings':j['settings'],'checks':j['checks']}


def undo():
    j=json.loads(JOURNAL.read_text())
    for text,original in j['files'].items():
        path=Path(text)
        if path.is_symlink() or path.read_text()!=original:raise RuntimeError('External file drift: '+text)
    for name in j['timers']:run('systemctl','disable','--now',name)
    for text in j['files']:Path(text).unlink()
    run('systemctl','daemon-reload')
    if j.get('created_aide_directory'):Path('/etc/aide').rmdir()
    if 'sshd' in j:
        path=Path('/etc/ssh/sshd_config');info=path.stat();saved=j['sshd']
        if info.st_ino!=saved['inode'] or stat.S_IMODE(info.st_mode)!=saved['after']:raise RuntimeError('SSH configuration drift')
        path.chmod(saved['before'])
    if 'sysstat_previous' in j:
        saved=j['sysstat_previous']
        if saved['is-enabled']=='disabled':run('systemctl','disable','sysstat-collect.timer')
        if saved['is-active']!='active':run('systemctl','stop','sysstat-collect.timer')
    for s in reversed(j['settings']):settings(s,True)
    return {'restored':True,'timers_removed':j['timers']}


if __name__=='__main__':
    print(json.dumps({'apply':apply,'rollback':undo}[sys.argv[1]]()))
