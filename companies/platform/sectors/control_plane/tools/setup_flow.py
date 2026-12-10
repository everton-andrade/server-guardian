"""A common, readable installation entry point for the four supported profiles."""
import argparse
import importlib.util
import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path
from release_identity import ROOT, identity


def preflight(root=ROOT, release=None):
    release = platform.freedesktop_os_release() if release is None else release
    policy=json.loads((root/'release/acceptance-policy.json').read_text())
    supported=any(release.get('ID')==p['os_id'] and release.get('VERSION_ID')==p['version_id'] for p in policy['profiles'].values())
    missing=[]
    for command in ('bash','flock','install'):
        if not shutil.which(command): missing.append(command)
    if not importlib.util.find_spec('cryptography'): missing.append('python3-cryptography')
    # The privileged installer uses the system interpreter, even inside a venv.
    try:
        result=subprocess.run(['/usr/bin/python3','-I','-c','import cryptography, sqlite3'],capture_output=True,timeout=10)
        if result.returncode and 'python3-cryptography' not in missing: missing.append('python3-cryptography')
    except OSError: missing.append('/usr/bin/python3')
    if os.geteuid()!=0 and not shutil.which('sudo'): missing.append('sudo')
    available=shutil.disk_usage(root).free
    return dict(schema='sg.setup.check.v1',supported=supported,os_id=release.get('ID'),
                version_id=release.get('VERSION_ID'),python_supported=sys.version_info>=(3,10),
                free_bytes=available,minimum_free_bytes=64*1024*1024,missing=missing,
                ready=supported and sys.version_info>=(3,10) and not missing and available>=64*1024*1024,
                product=identity(root))


def main():
    p=argparse.ArgumentParser(description='Instalar o componente local, sem aplicar hardening.')
    p.add_argument('action',choices=['check','install'],nargs='?',default='check')
    p.add_argument('--confirm',action='store_true')
    p.add_argument('--json',action='store_true')
    args=p.parse_args()
    try:
        result=preflight()
        if args.json: print(json.dumps(result,ensure_ascii=False,indent=2))
        else:
            print('Server Guardian '+result['product']['version'])
            print('Sistema: '+str(result['os_id'])+' '+str(result['version_id']))
            print('Pronto para instalar.' if result['ready'] else 'Resolva os pré-requisitos antes de instalar.')
            if result['missing']: print('Faltando: '+', '.join(result['missing']))
            if result['supported'] and 'python3-cryptography' in result['missing']:
                print('Prepare as dependências: sudo apt-get update && sudo apt-get install -y python3-cryptography')
            print('A instalação do código não aplica controles nem troca identidades.')
        if not result['ready']: p.exit(2)
        if args.action=='install':
            if not args.confirm: p.exit(2,'Revise o diagnóstico e use: python3 guardian-setup.py install --confirm\n')
            command=['bash',str(ROOT/'hardening/install.sh')]
            if os.geteuid()!=0: command.insert(0,'sudo')
            subprocess.run(command,check=True)
            print('Instalação concluída. Próximo passo: docs/TESTE-UMA-MAQUINA.md (preparar identidade e revisar um controle).')
    except (OSError,ValueError,subprocess.CalledProcessError) as exc:
        p.exit(2,'Instalação interrompida; não force nem apague o estado. Diagnóstico: '+str(exc)+'\n')
