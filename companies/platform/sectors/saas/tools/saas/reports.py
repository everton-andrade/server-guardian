"""Private, offline HTML/JSON views of tenant-scoped machine health and history."""
from collections import Counter
from datetime import datetime,timezone
from html import escape
import json
import os
from pathlib import Path
import re

from .models import SaaSError
from .storage import outside_code

from .diagnostic_view import LABELS as DIAGNOSTIC_LABELS

LABELS=dict(current='Em dia',attention='Precisa de atenção',stale='Verificação atrasada',unavailable='Sem conexão verificada',
            security_configuration_unknown='Observação de configurações de segurança incompleta',updates_pending='Atualizações disponíveis',reboot_pending='Reinício indicado',reboot_unknown='Necessidade de reinício não confirmada',
            maintenance_unknown='Manutenção não observada',update_catalog_unknown_or_stale='Catálogo de atualizações antigo ou desconhecido')

LABELS.update(DIAGNOSTIC_LABELS)

class Reports:
    def __init__(self,machines):self.machines=machines;self.service=machines.service

    def dashboard(self,token,organization,group=None):
        items=self.machines.list(token,organization,group)
        selected={m['id'] for m in items}
        with self.service._operation(token,'dashboard_pending') as (db,actor):
            self.machines.scope(db,actor,organization)
            pending=[dict(id=r['id'],control=r['control'],status=r['status'],machines=json.loads(r['machines'])) for r in db.execute(
                "SELECT id,control,status,machines FROM machine_operations WHERE organization_id=? AND status NOT IN ('completed','restored','cancelled') ORDER BY updated DESC LIMIT 1000",(organization,))]
        pending=[p for p in pending if selected.intersection(p['machines'])]
        return dict(schema='sg.saas.dashboard.v1',organization_id=organization,generated_at=self.service.auth.clock(),
                    counts=dict(Counter(m['status'] for m in items)),machines=items,pending_operations=pending,
                    guidance='Reveja os alertas. Atualizar o catálogo e reiniciar são ações administrativas separadas. Nenhuma correção é aplicada por esta consulta.')

    def monthly(self,token,organization,month):
        if not isinstance(month,str) or not re.fullmatch(r'\d{4}-\d{2}',month):raise SaaSError('invalid_input','Use mês no formato AAAA-MM.')
        try:
            year,number=map(int,month.split('-'));start=datetime(year,number,1,tzinfo=timezone.utc)
            end=datetime(year+1,1,1,tzinfo=timezone.utc) if number==12 else datetime(year,number+1,1,tzinfo=timezone.utc)
        except ValueError:raise SaaSError('invalid_input','Mês inválido.') from None
        with self.service._operation(token,'monthly_report') as (db,actor):
            self.machines.scope(db,actor,organization)
            args=(organization,start.timestamp(),end.timestamp())
            observations=db.execute('SELECT o.id,o.machine_id,o.at,o.drift FROM machine_observations o JOIN machines m ON m.id=o.machine_id WHERE m.organization_id=? AND o.at>=? AND o.at<? ORDER BY o.at,o.id LIMIT 1001',args).fetchall()
            operations=db.execute('SELECT id,control,status,created,updated FROM machine_operations WHERE organization_id=? AND updated>=? AND updated<? ORDER BY updated,id LIMIT 1001',args).fetchall()
            events=db.execute('SELECT at,action,target,outcome FROM audit WHERE organization_id=? AND at>=? AND at<? ORDER BY at,id LIMIT 1001',args).fetchall()
            history=[dict(id=r['id'],machine_id=r['machine_id'],at=r['at'],changes=json.loads(r['drift'])) for r in observations[:1000]]
        return dict(schema='sg.saas.monthly.v1',organization_id=organization,month=month,timezone='UTC',generated_at=self.service.auth.clock(),
                    observations=history,operations=[dict(r) for r in operations[:1000]],events=[dict(r) for r in events[:1000]],
                    truncated=any(len(rows)>1000 for rows in (observations,operations,events)),
                    summary=dict(observations_shown=len(history),observations_with_changes=sum(bool(o['changes']) for o in history),operations_shown=min(len(operations),1000)),
                    guidance='O mês usa horários UTC do Controller. Operações são selecionadas pela última atualização; eventos mantêm as transições administrativas. O painel abaixo mostra a situação atual, não uma reconstrução do fim do mês.',
                    current=self.dashboard(token,organization))


def render(document):
    dashboard=document.get('current',document)
    parts=['<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">',
           '<title>Server Guardian — saúde das máquinas</title><style>body{font:17px/1.5 system-ui;max-width:1100px;margin:auto;padding:24px;color:#183531;background:#f5faf8}article{background:white;padding:20px;margin:16px 0;border:1px solid #bad4ca;border-radius:12px}table{border-collapse:collapse;width:100%}th,td{padding:10px;text-align:left;border-bottom:1px solid #ddd;overflow-wrap:anywhere}.scroll{overflow:auto}pre{white-space:pre-wrap;overflow-wrap:anywhere}h1{font-size:2rem}@media print{body{background:white;padding:0}article{break-inside:avoid}}</style>',
           '<h1>Server Guardian</h1><p>Está tudo funcionando? Existe algo que precisa de atenção?</p>',
           '<p>Organização: '+escape(document['organization_id'])+'</p>']
    if 'month' in document:
        parts+=['<h2>Relatório mensal — '+escape(document['month'])+'</h2>','<p>'+escape(document['guidance'])+'</p>',
                '<p>Observações: '+str(document['summary']['observations_shown'])+' · Com mudanças: '+str(document['summary']['observations_with_changes'])+'</p>']
        if document['truncated']:parts.append('<p><strong>Relatório limitado a 1000 registros por seção; há mais dados no estado privado.</strong></p>')
    parts.append('<h2>Situação atual</h2>')
    if not dashboard['machines']:parts.append('<p>Nenhuma máquina cadastrada. Crie um convite e valide a conexão do Agent.</p>')
    for machine in dashboard['machines']:
        maintenance=machine['maintenance']
        parts+=['<article><h3>'+escape(machine['name'])+'</h3><p>'+escape(LABELS.get(machine['status'],machine['status']))+' · Grupo: '+escape(machine['group'])+'</p>',
                '<ul>'+''.join('<li>'+escape(LABELS.get(issue,issue))+'</li>' for issue in machine['issues'])+'</ul>',
                '<p>Atualizações no catálogo local: '+escape(str(maintenance.get('updates','Desconhecido')))+' · De origem security: '+escape(str(maintenance.get('security_updates','Desconhecido')))+'</p>',
                '<p>Última verificação: '+escape(datetime.fromtimestamp(machine['last_verified'],timezone.utc).isoformat() if machine['last_verified'] is not None else 'Nunca')+'</p>']
        from .diagnostic_view import render as diagnostic_render
        parts.append(diagnostic_render(machine))
        if machine['changes']:parts+=['<details><summary>Mudanças desde a referência aprovada</summary><pre>'+escape(json.dumps(machine['changes'],ensure_ascii=False,indent=2))+'</pre></details>']
        parts.append('</article>')
    from tools.fleet_report import table,BATCH_LABEL
    status_labels=dict(BATCH_LABEL,ready='Plano pronto para revisão',needs_review='Revisão necessária',planning='Planejando',cancelled='Plano cancelado')
    parts+=['<h2>Operações pendentes</h2>',table(['Controle','Situação','ID'],[(o['control'],status_labels.get(o['status'],o['status']),o['id']) for o in dashboard.get('pending_operations',[])],'Nenhuma operação pendente registrada.')]
    if 'operations' in document:
        parts+=['<h2>Operações do mês</h2>',table(['Controle','Situação','ID'],[(o['control'],status_labels.get(o['status'],o['status']),o['id']) for o in document['operations']],'Nenhuma operação no período.')]
    if 'observations' in document:
        parts+=['<h2>Verificações do mês</h2>',table(['Máquina','Horário UTC','Mudanças observadas'],[(o['machine_id'],datetime.fromtimestamp(o['at'],timezone.utc).isoformat(),', '.join(o['changes']) or 'Sem mudanças desde a referência') for o in document['observations']],'Nenhuma coleta no período.')]
    if 'events' in document:
        parts+=['<details><summary>Histórico administrativo para diagnóstico</summary>',table(['Ação','Resultado','Alvo'],[(e['action'],e['outcome'],e['target']) for e in document['events']],'Nenhum evento.'),'</details>']
    parts+=['<p>'+escape(dashboard['guidance'])+'</p>','<footer>Relatório privado e estático. Não é certificação de segurança nem prova de reboot. Preserve as evidências assinadas e os backups.</footer></html>']
    return ''.join(parts)


def export(document,directory):
    directory=Path(directory).absolute();outside_code(directory)
    directory.mkdir(mode=0o700,parents=True,exist_ok=False)
    for name,body in (('relatorio.json',json.dumps(document,ensure_ascii=False,indent=2)+'\n'),('relatorio.html',render(document))):
        fd=os.open(directory/name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        with os.fdopen(fd,'w') as f:f.write(body);f.flush();os.fsync(f.fileno())
    return dict(directory=str(directory),html=str(directory/'relatorio.html'),json=str(directory/'relatorio.json'))
