"""Local audit and human roadmap. No paid scans or automatic hardening."""
import argparse
import json
from pathlib import Path
import sys
from .engine import observe,REFERENCE,MANUAL
from .report import export


def read(path,limit):
    if path is None:return None
    if path.is_symlink() or path.stat().st_size>limit:raise ValueError('Arquivo de entrada inválido/grande')
    return json.loads(path.read_text())


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);commands=parser.add_subparsers(dest='action',required=True)
    audit=commands.add_parser('audit');audit.add_argument('--output',type=Path,required=True);audit.add_argument('--policy',type=Path);audit.add_argument('--ssh-context',type=Path)
    commands.add_parser('scope')
    args=parser.parse_args(argv)
    try:
        if args.action=='scope':print(json.dumps(dict(reference=REFERENCE,manual_items=sum(map(len,MANUAL.values())),certified=False,score=None,mode='read_only',apply='Use guardian-security.py operacao ...; delegates existing guardian-ops with pinned identities, approved plan and rollback'),ensure_ascii=False,indent=2));return 0
        report=observe(read(args.policy,16000),read(args.ssh_context,2048));result=export(report,args.output)
        print('Diagnóstico local concluído, sem alterar o sistema.')
        print('Relatório: '+result['html']);print('Estados: '+json.dumps(report['summary'],ensure_ascii=False))
        print('Não é certificação CompTIA nem prova de segurança total. Reboot, recuperação e itens humanos continuam exigindo evidência.')
        return 0 if report['supported'] else 2
    except (OSError,ValueError,KeyError,RuntimeError,ImportError) as exc:
        print('Não foi possível concluir: '+type(exc).__name__+'. Confira dependências do projeto, entradas e pasta de saída nova.',file=sys.stderr);return 1


if __name__=='__main__':raise SystemExit(main())
