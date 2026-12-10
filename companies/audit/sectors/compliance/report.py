"""Private local HTML/Markdown/JSON; alerts survive partial execution."""
import html
import json
import os
from pathlib import Path

ROOT=Path(__file__).resolve().parents[4]
STATES={'not_evaluated':'Não avaliado','partial_observation':'Observação parcial — não comprova conformidade','attention_observed':'Observação requer atenção'}


def render(document):
    esc=lambda value:html.escape(str(value))
    banners=''.join('<li><strong>'+esc(a['profile']+' / '+a['code'])+'</strong>: '+esc(a['message'])+'</li>' for a in document['alerts'])
    sections=[]
    for profile in document['profiles']:
        rows=[]
        for row in profile['requirements']:
            observations='; '.join(f['id']+': '+f['status'] for f in row['observations']) or 'Sem evidência local de apoio'
            rows.append('<tr>'+''.join('<td>'+esc(value)+'</td>' for value in (row['id'],row['title'],STATES[row['assessment']],observations,row['evidence_required']))+'</tr>')
        sections.append('<section><h2>'+esc(profile['title'])+'</h2><p>Resultado: '+esc(profile['status'])+' · '+esc(len(rows))+' itens · '+esc(profile['summary'])+'</p><details><summary>Abrir requisitos e pendências</summary><table><tr><th>ID</th><th>Requisito/tarefa</th><th>Avaliação</th><th>Observações</th><th>Próximo passo</th></tr>'+''.join(rows)+'</table></details></section>')
    return '<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Guardian — perfis e alertas</title><style>body{font:16px/1.5 system-ui;max-width:1200px;margin:auto;padding:20px}table{border-collapse:collapse;width:100%}td,th{border:1px solid #aaa;padding:8px;text-align:left;vertical-align:top}details{overflow:auto}.alerts{background:#fff3cf;padding:20px}section{margin:24px 0}</style><h1>Perfis de segurança — avaliação parcial</h1><p>Somente leitura. Nenhuma alteração de sistema. Não é certificação nem avaliação integral de conformidade. Desconhecido não significa aprovado. Nenhum envio externo.</p><h2>Alertas — '+str(len(document['alerts']))+'</h2><ul class="alerts">'+banners+'</ul>'+''.join(sections)+'<p>Snapshot local: '+esc(document['observation_sha256'])+'. Este hash não é recibo assinado do Agent. Reboot, rollback e auditoria independente não foram homologados nesta rodada.</p></html>'


def export(document,output):
    output=Path(output).absolute()
    if output.is_symlink() or output.resolve().is_relative_to(ROOT):raise ValueError('Guarde resultados privados fora do código/Git')
    output.mkdir(parents=True,mode=0o700,exist_ok=False)
    def write(name,value):
        text=value if isinstance(value,str) else json.dumps(value,ensure_ascii=False,indent=2)+'\n'
        fd=os.open(output/name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        with os.fdopen(fd,'w') as stream:stream.write(text)
    write('resultado.json',document);write('alertas.json',document['alerts']);write('relatorio.html',render(document))
    md=['# Perfis de segurança — avaliação parcial','', 'Somente leitura; sem certificação nem afirmação de conformidade integral.','', '## Alertas','']
    md+=['- '+a['profile']+' / '+a['code']+': '+a['message'] for a in document['alerts']]
    tasks=[]
    for p in document['profiles']:
        md+=['','## '+p['title'],'',f"Estado: {p['status']}; itens: {len(p['requirements'])}; resultados: {p['summary']}"]
        for row in p['requirements']:tasks.append(dict(profile=p['profile'],requirement=row['id'],title=row['title'],owner=None,scope=None,evidence_references=[],reviewer=None,reviewed_at=None,status='pending_review'))
    write('RESUMO.md','\n'.join(md)+'\n');write('tarefas.json',dict(schema='sg.compliance.tasks.v1',note='Rascunho manual; preencher não concede conformidade nem autoriza mudanças',tasks=tasks))
    return dict(status='completed_with_alerts',output=str(output),alerts=len(document['alerts']),profiles=len(document['profiles']),html=str(output/'relatorio.html'),external_transmission=False)
