"""Local company discovery and dispatch through the existing approved CLIs."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from .layout import ROOT,COMPANIES
from .registry import company,inspect

ROUTES={
    'pentest':{'catalogo':['-m','companies.pentest.sectors.scenarios.cli']},
    'response':{'web':['-m','companies.response.sectors.incidents.web'],'incidents':['-m','companies.response.sectors.incidents.cli']},
    'platform':{'standards':['guardian-standards.py'],'saas':['guardian-saas.py'],'hardening':['guardian-ops.py'],'diagnose':['guardian-diagnostics.py'],'version':['guardian-version.py']},
    'labs':{'scenario':['-m','companies.labs.sectors.scenario.cli'],'data':['-m','companies.labs.sectors.synthetic.cli'],'manage':['lab/manage.py'],'replica':['-m','companies.labs.sectors.replicas.cli']},
    'audit':{'profiles':['guardian-profiles.py'],'security':['-m','companies.audit.sectors.debian_security.cli'],'diagnose':['guardian-diagnostics.py'],'qualification':['lab/verify_parity.py']},
    'commerce':{'distribution':['-m','modules.module_08.distribution.cli'],'billing':['-m','companies.commerce.sectors.billing.cli']},
}


def main(argv=None):
    parser=argparse.ArgumentParser(description='Server Guardian: empresas, contratos e comandos compatíveis.')
    commands=parser.add_subparsers(dest='command',required=True)
    commands.add_parser('inventory');commands.add_parser('check')
    show=commands.add_parser('company');show.add_argument('id',choices=COMPANIES)
    pack=commands.add_parser('package');pack.add_argument('--output',type=Path,required=True)
    profile=commands.add_parser('profile-check');profile.add_argument('file',type=Path)
    source=commands.add_parser('source');source.add_argument('path')
    test=commands.add_parser('test');test.add_argument('id',choices=COMPANIES);test.add_argument('--output',required=True)
    run=commands.add_parser('run');run.add_argument('id',choices=COMPANIES);run.add_argument('route');run.add_argument('arguments',nargs=argparse.REMAINDER)
    args=parser.parse_args(argv)
    if args.command=='source':
        from .layout import implementation
        from .registry import owner
        path=implementation(args.path)
        if not path.is_file():parser.error('Arquivo indisponível.')
        print(json.dumps(dict(path=str(path.relative_to(ROOT)),company=owner(args.path)),ensure_ascii=False));return 0
    if args.command=='package':
        from .package import package
        print(json.dumps(package(ROOT,args.output),indent=2));return 0
    if args.command=='profile-check':
        from companies.labs.profiles import validate_profile
        if args.file.stat().st_size>64000:parser.error('Perfil acima de 64 KB.')
        print(json.dumps(validate_profile(json.loads(args.file.read_text())),ensure_ascii=False,indent=2));return 0
    if args.command in ('inventory','check'):
        report=inspect();print(json.dumps(report,ensure_ascii=False,indent=2));return 0 if report['status']=='passed' else 1
    if args.command=='company':print(json.dumps(company(args.id),ensure_ascii=False,indent=2));return 0
    if args.command=='test':
        return subprocess.call([sys.executable,str(ROOT/'guardian-test.py'),'--battery',args.id,'--output',args.output])
    if args.route not in ROUTES[args.id]:parser.error('Rota indisponível para esta empresa.')
    target=ROUTES[args.id][args.route]
    command=[sys.executable]+(target if target[0]=='-m' else [str(ROOT/target[0])])
    return subprocess.call(command+args.arguments,cwd=ROOT)


def company_main(identifier,argv=None):
    parser=argparse.ArgumentParser(description=company(identifier)['name'])
    parser.add_argument('route',choices=['about',*ROUTES[identifier]])
    parser.add_argument('arguments',nargs=argparse.REMAINDER)
    args=parser.parse_args(argv)
    return main(['company',identifier] if args.route=='about' else ['run',identifier,args.route,*args.arguments])
