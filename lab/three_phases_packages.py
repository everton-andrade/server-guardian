"""Reversible defensive package trial for the disposable three-phase guests."""
import argparse
import json
from pathlib import Path
import re
import subprocess

STATE=Path('/var/lib/guardian-three-phases')
PACKAGES=('debsums','acct','sysstat','auditd','aide')
APT=['apt-get','-o','Dir::Etc::sourcelist='+str(STATE/'sources.list'),'-o','Dir::Etc::sourceparts=-',
     '-o','Dir::State::lists='+str(STATE/'lists'),'-o','Acquire::http::Proxy=http://127.0.0.1:18988',
     '-o','Acquire::Languages=none','-o','APT::Install-Recommends=false','-o','Dpkg::Use-Pty=0']


def call(args):
    p=subprocess.run(args,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=650)
    if p.returncode:raise RuntimeError(p.stdout[-1200:])
    return p.stdout


def inventory():
    text=call(['dpkg-query','-W','-f=${db:Status-Abbrev} ${binary:Package} ${Version}\\n'])
    return dict(line[4:].split(None,1) for line in text.splitlines() if line.startswith('ii '))


def raw(name):
    return name.split(':')[0]


def save(data):
    temp=STATE/'intent.tmp'
    temp.write_text(json.dumps(data,indent=2));temp.replace(STATE/'intent.json')


def apply():
    STATE.mkdir(mode=0o700)
    before=inventory()
    result={'before':before,'installed':[],'skipped':{},'requested':[]}
    save(result)
    distro=Path('/etc/os-release').read_text()
    if 'ID=ubuntu' in distro:
        sources=['deb [signed-by=/usr/share/keyrings/ubuntu-archive-keyring.gpg] http://archive.ubuntu.com/ubuntu noble main universe',
                 'deb [signed-by=/usr/share/keyrings/ubuntu-archive-keyring.gpg] http://archive.ubuntu.com/ubuntu noble-updates main universe',
                 'deb [signed-by=/usr/share/keyrings/ubuntu-archive-keyring.gpg] http://security.ubuntu.com/ubuntu noble-security main universe']
    elif 'ID=debian' in distro:
        sources=['deb [signed-by=/usr/share/keyrings/debian-archive-keyring.gpg] http://deb.debian.org/debian trixie main',
                 'deb [signed-by=/usr/share/keyrings/debian-archive-keyring.gpg] http://security.debian.org/debian-security trixie-security main']
    else:raise ValueError('Unsupported guest')
    (STATE/'sources.list').write_text('\n'.join(sources)+'\n')
    (STATE/'lists/partial').mkdir(parents=True)
    try:
        call(APT+['update','--error-on=any'])
    except RuntimeError as exc:
        result['skipped']['index']=str(exc);save(result)
        return {k:v for k,v in result.items() if k!='before'}
    existing={raw(n) for n in before}
    for package in PACKAGES:
        if package in existing:
            result['skipped'][package]='already installed';continue
        try:
            plan=call(APT+['-s','--no-remove','install',package])
            names=re.findall(r'^Inst (\S+)',plan,re.M)
            if existing.intersection(map(raw,names)) or re.search(r'^(Remv|Purg) ',plan,re.M):
                result['skipped'][package]='would change an existing package';continue
            result['requested'].append(package)
            save(result)
            call(APT+['--no-remove','-y','install',package])
        except RuntimeError as exc:
            result['skipped'][package]=str(exc)
        finally:
            actual=inventory()
            result['installed']=sorted(set(actual)-set(before))
            save(result)
            if any(actual.get(k)!=v for k,v in before.items()):
                raise RuntimeError('Baseline package versions changed')
    return {k:v for k,v in result.items() if k!='before'}


def rollback():
    record=json.loads((STATE/'intent.json').read_text())
    before=record['before'];actual=inventory()
    additions=set(actual)-set(before)
    if additions!=set(record['installed']) or any(actual.get(k)!=v for k,v in before.items()):
        raise RuntimeError('External package drift; refusing purge')
    if additions:
        args=['apt-get','-o','APT::Get::AutomaticRemove=false','purge',*sorted(additions)]
        planned=call([args[0],'-s',*args[1:]])
        removed=set(map(raw,re.findall(r'^(?:Remv|Purg) (\S+)',planned,re.M)))
        if removed!=set(map(raw,additions)) or re.search('^Inst ',planned,re.M):
            raise RuntimeError('Unexpected purge plan')
        call([args[0],'-y',*args[1:]])
    if inventory()!=before:raise RuntimeError('Package rollback did not match original versions')
    return {'published_package_inventory_restored':True,'removed':sorted(additions)}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('apply','rollback'))
    args=parser.parse_args()
    print(json.dumps((apply if args.action=='apply' else rollback)()))
