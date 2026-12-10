"""Local draft -> review -> consent -> generation. No transport is implemented."""
import hashlib
import html
import json
import os
from pathlib import Path
import stat
from datetime import datetime,timezone
from ..synthetic.model import Profile
from ..synthetic.generate import generate
from ..synthetic.storage import outside,write,export
from .shape import shape,generate_shape
from .collect import validate_source


def digest(value):return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()


def private(directory):
    path=Path(directory).absolute();info=path.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid!=os.getuid() or info.st_mode&0o077:raise ValueError('Use diretório local privado 0700, sem link')
    return path


def load(directory):
    directory=private(directory);path=directory/'draft.json'
    if path.is_symlink() or path.stat().st_mode&0o077 or path.stat().st_size>4*1024*1024:raise ValueError('Perfil local inválido ou sem privacidade')
    value=json.loads(path.read_text());Profile.read(value['generation'])
    if value.get('schema')!='sg.lab.scenario.v1' or value.get('network')!='disabled':raise ValueError('Contrato local inválido')
    validate_source(value['source'])
    return directory,value


def prepare(profile,source,directory):
    profile=profile if isinstance(profile,Profile) else Profile.read(profile)
    validate_source(source)
    if source['tables'] and profile.records>1000:raise ValueError('Cenário com estrutura personalizada: até 1000 registros por tabela')
    directory=outside(directory);directory.mkdir(parents=True,mode=0o700)
    draft=dict(schema='sg.lab.scenario.v1',generation=dict(company=profile.company,sector=profile.sector,records=profile.records,seed=profile.seed),source=source,network='disabled',source_rows_collected=False)
    write(directory/'draft.json',draft)
    event(directory,'draft_created',dict(source=source['kind'],tables=len(source['tables']),source_rows_collected=False,external_transmission=False))
    return review(directory)


def review(directory):
    directory,draft=load(directory);source=draft['source'];normalized=shape(source);code=digest(draft)
    result=dict(schema='sg.lab.scenario.review.v1',status='awaiting_local_consent',review_sha256=code,company=draft['generation']['company'],sector=draft['generation']['sector'],tables=len(source['tables']),columns=sum(len(t['columns']) for t in source['tables']),source=source['kind'],unresolved_references=normalized['unresolved_references'],
                local_write='New synthetic SQLite, JSON and CSV in this scenario directory only; original source database is never modified',network='disabled',external_transmission=False,source_rows_collected=False,
                limitations=['Schema is metadata only; CHECK/defaults/triggers/unique/business semantics are not imported','Sector data and structural fixture are separate; automatic semantic mapping to the customer application is not claimed','Consent to local generation does not authorize export, upload or hardening'])
    escape=lambda value:html.escape(str(value))
    rows=''.join('<tr><td>'+escape(table['name'])+'</td><td>'+', '.join(escape(c['name'])+' ('+escape(c['type'])+')' for c in table['columns'])+'</td><td>'+str(len(table['foreign_keys']))+'</td></tr>' for table in source['tables'])
    page='<h1>Revise antes de gerar</h1><p>Empresa fictícia: <strong>'+escape(result['company'])+'</strong>. Setor: '+escape(result['sector'])+'.</p>'
    page+='<p>Fonte local: '+escape(source['kind'])+'. Tabelas/modelos: '+str(result['tables'])+'. Colunas: '+str(result['columns'])+'. Relações não resolvidas: '+str(result['unresolved_references'])+'.</p>'
    page+='<h2>O que acontecerá</h2><ul><li>Serão criados arquivos JSON, CSV e um banco SQLite inteiramente fictício nesta pasta.</li><li>O banco ou arquivo de origem não receberá alterações. Nenhum registro do banco foi consultado.</li><li>Envio pela rede está desabilitado. Não há integração de upload ou gravação em banco remoto.</li><li>A aprovação GERAR vale somente para esta versão do perfil e para a geração local. Exportação exige outra confirmação.</li></ul>'
    page+='<h2>Estrutura selecionada</h2><table><tr><th>Objeto</th><th>Campos e tipos</th><th>Relações</th></tr>'+rows+'</table>'
    page+='<h2>Limitações</h2><p>Somente metadados de estrutura foram usados. Defaults, CHECKs, triggers, índices únicos e regras da aplicação original não são importados. A base do setor e a amostra estrutural são conjuntos separados; não existe mapeamento semântico automático para a aplicação do cliente.</p>'
    page+='<p>Revisão: <code>'+code+'</code>. Volte ao terminal e confirme GERAR somente se concordar em criar o novo banco de teste local.</p>'
    (directory/'REVISAO.html').write_text('<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Revisão local</title><style>body{font:16px/1.6 system-ui;max-width:1050px;margin:2rem auto;padding:1rem}table{border-collapse:collapse;width:100%}td,th{border:1px solid #ccc;padding:.5rem;text-align:left}code{overflow-wrap:anywhere}</style>'+page+'</html>');(directory/'REVISAO.html').chmod(0o600)
    return result


def event(directory,action,payload):
    path=directory/'consent.jsonl'
    if path.exists():
        info=path.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_uid!=os.getuid() or info.st_mode&0o077 or info.st_nlink!=1:raise ValueError('Registro de consentimento precisa ser privado e sem links')
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_APPEND|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'a') as stream:stream.write(json.dumps(dict(at=datetime.now(timezone.utc).isoformat(),actor='local_operator',action=action,details=payload),ensure_ascii=False)+'\n')
    path.chmod(0o600)


def approve(directory,review_sha256,confirmation):
    directory,draft=load(directory)
    if confirmation!='GERAR' or review_sha256!=digest(draft):raise ValueError('Revise o perfil atual e confirme GERAR com seu hash')
    approval=dict(schema='sg.lab.local.consent.v1',action='generate_local',draft_sha256=review_sha256,destination='local_scenario_directory',external_transmission=False)
    event(directory,'approve_local_generation',approval);write(directory/'approval.json',approval)
    return dict(status='approved_local_only',review_sha256=review_sha256)


def generate_scenario(directory):
    directory,draft=load(directory);path=directory/'approval.json'
    if path.is_symlink() or not path.is_file() or path.stat().st_mode&0o077:raise ValueError('Aprovação local explícita necessária')
    approval=json.loads(path.read_text())
    if approval.get('action')!='generate_local' or approval.get('draft_sha256')!=digest(draft) or approval.get('external_transmission') is not False:raise ValueError('O perfil mudou; revise e aprove novamente')
    if (directory/'generated').exists():raise FileExistsError('Dados anteriores preservados; prepare outro cenário')
    if draft['source']['tables'] and shape(draft['source'])['unresolved_references']:raise ValueError('Inclua tabelas referenciadas antes de gerar')
    data=generate(draft['generation']);result=export(data,directory/'generated')
    try:
        if draft['source']['tables']:result['structural_fixture']=generate_shape(draft['source'],directory/'customer-shape.sqlite3',draft['generation']['records'],draft['generation']['seed'])
    except BaseException:
        write(directory/'generation-result.json',dict(status='partial_failure',sector_dataset_preserved=True,external_transmission=False));raise
    event(directory,'generated_local',dict(draft_sha256=digest(draft),external_transmission=False))
    result.update(external_transmission=False,source_database_modified=False);write(directory/'generation-result.json',result)
    return result


def public_profile(directory):
    _,draft=load(directory);source=draft['source']
    return dict(schema='sg.lab.anonymous.profile.v1',generation=dict(draft['generation'],company='anonymous-client'),source_kind=source['kind'],shape=shape(source),os=source.get('os'),applications=source.get('applications',[]),source_rows_included=False,original_names_included=False,source_paths_included=False)


def export_profile(directory,destination,review_sha256,confirmation):
    directory,_=load(directory);payload=public_profile(directory)
    if confirmation!='EXPORTAR' or review_sha256!=digest(payload):raise ValueError('Revise o perfil anonimizado e confirme EXPORTAR com seu hash')
    destination=Path(destination).absolute()
    if destination.exists() or destination.is_symlink() or destination.resolve().is_relative_to(Path(__file__).resolve().parents[4]):raise ValueError('Escolha arquivo novo fora do código')
    destination.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    # This operation only creates a local file; no URL/HTTP/database transport exists.
    event(directory,'approve_local_file_export',dict(payload_sha256=review_sha256,destination=str(destination),external_transmission=False))
    fd=os.open(destination,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'w') as stream:json.dump(payload,stream,ensure_ascii=False,sort_keys=True,indent=2)
    destination.chmod(0o600)
    return dict(status='exported_local_file',output=str(destination),external_transmission=False,payload_sha256=review_sha256)
