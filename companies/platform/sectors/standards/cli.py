"""Local security choices; previews never apply hardening."""
import argparse
import json
import os
from pathlib import Path
from .policy import template,validate
from .references import catalog,REFERENCES,MODES,BLOCKS,IMPACTS
from .resolver import preview
from .report import render,IMPACT_LABELS
from .storage import read,write,directory


def save_preview(policy,output):
    result=preview(policy);output=directory(output)
    if any((output/name).exists() for name in ('policy.json','preview.json','PREVIA.html')):raise ValueError('Use uma pasta nova para preservar a revisão anterior')
    write(output/'policy.json',policy);write(output/'preview.json',result);write(output/'PREVIA.html',render(result))
    return dict(status='preview_only',output=str(output),review_hash=result['review_hash'],blocked=result['blockers'],external_transmission=False)


def wizard(output,ask=input,show=print):
    show('Assistente LOCAL. Nenhuma alteração no sistema e nenhum envio externo. Enter não aceita impactos.')
    modes=list(MODES);show('\n'.join(f'{i+1}. {MODES[m]["label"]}' for i,m in enumerate(modes)))
    def choose(prompt,values):
        number=int(ask(prompt))
        if not 1<=number<=len(values):raise ValueError('Opção fora da lista')
        return values[number-1]
    policy=template(choose('Número do modo: ',modes))
    if policy['mode']=='custom':
        refs=list(REFERENCES);show('\n'.join(f'{i+1}. {REFERENCES[r]["name"]}: {REFERENCES[r]["status"]}' for i,r in enumerate(refs)))
        policy['primary']=choose('Número da referência principal: ',refs)
        policy['additional']=[r.strip() for r in ask('Referências adicionais por ID, vírgula; vazio = nenhuma: ').split(',') if r.strip()]
        show('Blocos: '+', '.join(BLOCKS));policy['blocks']=[b.strip() for b in ask('Blocos por ID, separados por vírgula: ').split(',')]
    show('Papéis: controller, agent, workstation');policy['role']=ask('Papel [controller]: ').strip() or 'controller'
    used={i for r in catalog()['rules'] if r['block'] in policy['blocks'] and r['source'] in [policy['primary'],*policy['additional']] for i in r['impacts']}
    for impact in sorted(used):
        if ask(IMPACT_LABELS[impact]+'. Aceita esse impacto? Digite ACEITO: ').strip()=='ACEITO':policy['accepted_impacts'].append(impact)
    if ask('Definir janela agora? Digite SIM: ').strip()=='SIM':
        policy['maintenance_window']=dict(timezone=ask('Timezone IANA [America/Sao_Paulo]: ').strip() or 'America/Sao_Paulo',days=[int(n) for n in ask('Dias (0=segunda a 6=domingo), vírgula: ').split(',')],start=ask('Início HH:MM: ').strip(),end=ask('Fim HH:MM: ').strip())
    result=save_preview(validate(policy),output);show('Abra PREVIA.html na pasta '+str(output)+'. Nada foi aplicado.');return result


def main(argv=None):
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest='action',required=True)
    sub.add_parser('catalog')
    draft=sub.add_parser('template');draft.add_argument('--mode',choices=MODES,default='recommended');draft.add_argument('--output',type=Path,required=True)
    guide=sub.add_parser('wizard');guide.add_argument('--output',type=Path,required=True)
    review=sub.add_parser('preview');review.add_argument('policy',type=Path);review.add_argument('--output',type=Path,required=True)
    attach=sub.add_parser('attach');attach.add_argument('policy',type=Path);attach.add_argument('--state',type=Path,required=True)
    plan=sub.add_parser('plan');plan.add_argument('control');plan.add_argument('--state',type=Path,required=True)
    apply=sub.add_parser('apply');apply.add_argument('--state',type=Path,required=True);apply.add_argument('--approve',required=True)
    args=parser.parse_args(argv)
    try:
        if args.action=='catalog':result=catalog()
        elif args.action=='template':result=save_preview(template(args.mode),args.output)
        elif args.action=='wizard':result=wizard(args.output)
        elif args.action=='preview':result=save_preview(validate(read(args.policy)),args.output)
        else:
            from . import execution
            if args.action=='attach':result=execution.attach(args.state,read(args.policy))
            elif args.action=='plan':result=execution.plan(args.state,args.control)
            else:result=execution.apply(args.state,args.approve)
        print(json.dumps(result,ensure_ascii=False,indent=2));return 0
    except (ValueError,OSError,KeyError,TypeError,EOFError) as exc:
        print(json.dumps(dict(status='blocked',error=str(exc),external_transmission=False),ensure_ascii=False));return 2


if __name__=='__main__':raise SystemExit(main())
