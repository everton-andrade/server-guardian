"""Ordered partial profile reviews; skip blocked items with visible alerts."""
import argparse
import json
import sys
from pathlib import Path
from .catalog import ORDER,TITLES,inventory
from .engine import run_sequence
from .report import export
from ..debian_security.engine import observe
from ..debian_security.cli import read


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest='action',required=True)
    sub.add_parser('scope')
    cat=sub.add_parser('inventory');cat.add_argument('profile',choices=ORDER)
    run=sub.add_parser('run');run.add_argument('--profile',choices=ORDER,action='append');run.add_argument('--output',type=Path,required=True);run.add_argument('--policy',type=Path);run.add_argument('--ssh-context',type=Path)
    args=parser.parse_args(argv)
    try:
        if args.action=='scope':print(json.dumps(dict(order=ORDER,titles=TITLES,mode='read_only',certified=False,paid_services=False,external_transmission=False),ensure_ascii=False,indent=2));return 0
        if args.action=='inventory':print(json.dumps(inventory(args.profile),ensure_ascii=False,indent=2));return 0
        def progress(event,number,profile,status):
            label='Iniciando' if event=='started' else 'Finalizado'
            print(f'{label} {number}: {TITLES[profile]}'+(' — '+status if status else ''),file=sys.stderr,flush=True)
            if event=='finished' and status in ('partial','blocked','error'):print('ALERTA: '+profile+' exige revisão; a sequência continuará.',file=sys.stderr,flush=True)
        document=run_sequence(args.profile,collect=lambda:observe(read(args.policy,16000),read(args.ssh_context,2048)),on_progress=progress)
        result=export(document,args.output);print(json.dumps(result,ensure_ascii=False,indent=2))
        print('ALERTA: cobertura parcial; revise alertas.json e relatorio.html. Nenhum perfil foi declarado integralmente conforme.',file=sys.stderr)
        return 2 if document['alerts'] else 0
    except (OSError,ValueError,KeyError,TypeError,ImportError) as exc:
        print('Falha: '+type(exc).__name__+'. Confira entradas, dependências e uma pasta de saída nova. Nenhuma mudança de sistema foi executada.',file=sys.stderr);return 1


if __name__=='__main__':raise SystemExit(main())
