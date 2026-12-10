"""Guided local preparation with separate consent for collection/generation/export."""
import argparse
import json
from pathlib import Path
import sqlite3
from ..synthetic.model import Profile,SECTORS
from . import collect
from .service import prepare,review,approve,generate_scenario,public_profile,export_profile,digest

LABELS={'banking':'Bancário','commerce':'Comércio','industry':'Indústria','public':'Administração pública','logistics':'Logística','ecommerce':'E-commerce','services':'Serviços e terceirização','agro':'Agro','healthcare':'Saúde','education':'Educação','insurance':'Seguros','construction':'Construção','utilities':'Concessionárias','nonprofit':'Terceiro setor'}


def wizard(output,ask=input,show=print):
    show('Assistente local — nenhuma informação será enviada pela rede.')
    show('Fontes serão lidas apenas quando você confirmar. A geração cria bancos FICTÍCIOS locais, sem alterar a fonte.')
    company=ask('Identificador fictício da empresa [cliente-demo]: ').strip() or 'cliente-demo'
    show('\n'.join(f'{i+1}. {LABELS[s]}' for i,s in enumerate(SECTORS)))
    number=int(ask('Número do setor: '));sector=SECTORS[number-1] if 1<=number<=len(SECTORS) else ''
    records=int(ask('Quantidade de registros-base de TESTE [20]: ') or '20');profile=Profile(company,sector,records,42)
    kind=ask('Fonte: manual, sqlite, openapi ou settings [manual]: ').strip().lower() or 'manual'
    if kind=='manual':source=collect.manual()
    elif kind in ('sqlite','openapi','settings'):
        path=Path(ask('Caminho do arquivo LOCAL: ').strip());names=[]
        show('Serão coletados tipos, nomes e relações selecionadas. Registros do banco não serão consultados. Exemplos/segredos do JSON não serão preservados.')
        if ask('Digite COLETAR para autorizar essa leitura local: ').strip()!='COLETAR':return dict(status='cancelled_before_collection',external_transmission=False)
        if kind!='settings':
            available=collect.choices(path,kind)
            show('\n'.join(f'{i+1}. {json.dumps(name,ensure_ascii=False)}' for i,name in enumerate(available)))
            selected=[int(n.strip()) for n in ask('Números das tabelas/modelos permitidos, separados por vírgula: ').split(',')]
            if any(n<1 or n>len(available) for n in selected):raise ValueError('Seleção inválida')
            names=[available[n-1] for n in selected]
        source={'sqlite':lambda:collect.sqlite_schema(path,names),'openapi':lambda:collect.openapi_schema(path,names),'settings':lambda:collect.settings(path)}[kind]()
    else:raise ValueError('Fonte desconhecida')
    result=prepare(profile,source,output)
    show('Revise o arquivo privado: '+str(Path(output)/'REVISAO.html'))
    show(f"Setor: {LABELS[sector]}. Tabelas/modelos: {result['tables']}. Colunas: {result['columns']}. Relações não resolvidas: {result['unresolved_references']}.")
    show('Nenhum envio externo. O novo banco fictício será criado somente nesta pasta. Revisão: '+result['review_sha256'])
    if ask('Para criar os dados e o banco SQLite FICTÍCIO local, digite GERAR. Qualquer outra resposta cancela: ').strip()!='GERAR':return dict(status='draft_saved_not_approved',output=str(output),external_transmission=False)
    approve(output,result['review_sha256'],'GERAR');return generate_scenario(output)


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);commands=parser.add_subparsers(dest='action',required=True)
    guide=commands.add_parser('wizard');guide.add_argument('--output',type=Path,required=True)
    draft=commands.add_parser('prepare');draft.add_argument('--company',required=True);draft.add_argument('--sector',choices=SECTORS,required=True);draft.add_argument('--records',type=int,default=20);draft.add_argument('--seed',type=int,default=42);draft.add_argument('--output',type=Path,required=True)
    sources=draft.add_mutually_exclusive_group();sources.add_argument('--sqlite',type=Path);sources.add_argument('--openapi',type=Path);sources.add_argument('--settings',type=Path)
    draft.add_argument('--select',action='append',default=[]);draft.add_argument('--read-schema',action='store_true')
    for action in ('review','approve','generate','export-preview','export'):
        command=commands.add_parser(action);command.add_argument('directory',type=Path)
        if action in ('approve','export'):command.add_argument('--review-sha256',required=True);command.add_argument('--confirm',required=True)
        if action=='export':command.add_argument('--output',type=Path,required=True)
    args=parser.parse_args(argv)
    try:
        if args.action=='wizard':result=wizard(args.output)
        elif args.action=='prepare':
            profile=Profile(args.company,args.sector,args.records,args.seed)
            if (args.sqlite or args.openapi or args.settings) and not args.read_schema:raise ValueError('Confirme a leitura local com --read-schema; nenhuma coleta foi feita')
            if args.sqlite:source=collect.sqlite_schema(args.sqlite,args.select)
            elif args.openapi:source=collect.openapi_schema(args.openapi,args.select)
            elif args.settings:source=collect.settings(args.settings)
            else:source=collect.manual()
            result=prepare(profile,source,args.output)
        elif args.action=='review':result=review(args.directory)
        elif args.action=='approve':result=approve(args.directory,args.review_sha256,args.confirm)
        elif args.action=='generate':result=generate_scenario(args.directory)
        elif args.action=='export-preview':
            payload=public_profile(args.directory);result=dict(payload=payload,review_sha256=digest(payload),external_transmission=False,instruction='Revise o conteúdo. EXPORTAR apenas cria arquivo local; não transmite.')
        else:result=export_profile(args.directory,args.output,args.review_sha256,args.confirm)
        print(json.dumps(result,ensure_ascii=False,indent=2));return 0
    except (ValueError,OSError,RuntimeError,KeyError,TypeError,IndexError,EOFError,sqlite3.Error) as exc:
        print(json.dumps(dict(status='failed',error=str(exc),external_transmission=False),ensure_ascii=False));return 1


if __name__=='__main__':raise SystemExit(main())
