"""Tenant reports: aggregate by default; individuals are admin-only."""
from collections import Counter
from html import escape
import json

LABELS={'queued':'Agendado','dispatching':'Envio em andamento','accepted':'Aceito pelo transporte','failed':'Falha antes do envio','uncertain':'Resultado incerto','skipped':'Expirado/inativo','cancelled':'Cancelado','deferred':'Adiado por frequência','visit_unclassified':'Visita não classificada','interaction':'Ação explícita','reported':'Suspeita relatada','learned':'Reforço concluído','quiz_attempt':'Questão ainda não concluída'}
LABELS['acknowledged']='Relato atendido'


def report(training,token,organization,identifier,individual=False):
    with training.scope(token,organization,'report',individual) as (db,actor):
        campaign=training.campaign(db,organization,identifier)
        states=Counter(dict(db.execute('SELECT state,count(*) FROM training_jobs WHERE campaign_id=? GROUP BY state',(identifier,)).fetchall()))
        events=Counter(dict(db.execute('SELECT e.kind,count(*) FROM training_events e JOIN training_jobs j ON j.id=e.job_id WHERE j.campaign_id=? GROUP BY e.kind',(identifier,)).fetchall()))
        accepted=states.get('accepted',0)
        times=[r[0] for r in db.execute("SELECT e.at-j.accepted FROM training_events e JOIN training_jobs j ON j.id=e.job_id WHERE j.campaign_id=? AND e.kind='reported' AND j.accepted IS NOT NULL",(identifier,))]
        responses=[r[0] for r in db.execute("SELECT a.at-r.at FROM training_events a JOIN training_events r ON r.job_id=a.job_id JOIN training_jobs j ON j.id=a.job_id WHERE j.campaign_id=? AND a.kind='acknowledged' AND r.kind='reported'",(identifier,))]
        result=dict(schema='sg.training.report.v1',organization_id=organization,campaign_id=identifier,name=campaign['name'],status=campaign['status'],kind=campaign['kind'],generated_at=training.clock(),
                    counts=dict(states),events=dict(events),accepted_denominator=accepted,report_rate=round(events.get('reported',0)/accepted,4) if accepted else None,
                    mean_report_seconds=round(sum(max(0,t) for t in times)/len(times),2) if times else None,
                    mean_response_seconds=round(sum(max(0,t) for t in responses)/len(responses),2) if responses else None,erased_jobs=campaign['erased_jobs'],
                    scope='Filtros de e-mail podem abrir links automaticamente. Ações associadas ao link não comprovam a identidade da pessoa. Mensagem aceita não confirma entrega. Compare campanhas semelhantes; os resultados não são uma nota de segurança ou ranking.',
                    response_exercise=campaign['kind']=='response',production_incident=False)
        if individual:
            result['participants']=[dict(id=r['id'],name=r['name'],email=r['email'],run=r['run'],state=r['state'],error=r['error'],events=r['events'] or '') for r in db.execute('''SELECT j.id,p.name,p.email,j.run,j.state,j.error,group_concat(e.kind) AS events FROM training_jobs j
                JOIN training_people p ON p.id=j.person_id LEFT JOIN training_events e ON e.job_id=j.id
                WHERE j.campaign_id=? GROUP BY j.id ORDER BY j.run,p.name,j.id LIMIT 6000''',(identifier,))]
        return result


def listing(training,token,organization):
    with training.scope(token,organization,'campaign_list') as (db,_):
        return [dict(r) for r in db.execute('SELECT id,name,status,kind,starts,runs FROM training_campaigns WHERE organization_id=? ORDER BY created DESC,id LIMIT 200',(organization,))]


def pending(training,token,organization,identifier):
    from ..models import denied
    with training.scope(token,organization,'pending_reports') as (db,actor):
        if actor.role not in ('platform_admin','admin','operator'):raise denied()
        training.campaign(db,organization,identifier)
        return [dict(r) for r in db.execute('''SELECT j.id,e.at FROM training_jobs j JOIN training_events e ON e.job_id=j.id AND e.kind='reported'
            LEFT JOIN training_events a ON a.job_id=j.id AND a.kind='acknowledged' WHERE j.campaign_id=? AND a.job_id IS NULL ORDER BY e.at,j.id LIMIT 100''',(identifier,))]


def local_mailbox(training,token,organization):
    with training.scope(token,organization,'local_mailbox',True) as (db,_):
        return [dict(row) for row in db.execute('''SELECT j.token_secret,p.name,p.email,c.template FROM training_jobs j
            JOIN training_campaigns c ON c.id=j.campaign_id JOIN training_people p ON p.id=j.person_id
            WHERE c.organization_id=? AND j.transport='local' AND j.state='accepted' ORDER BY j.accepted DESC,j.id LIMIT 100''',(organization,))]


def render(document):
    if document.get('schema')=='sg.training.comparison.v1':
        additional='<article><h2>Comparação com '+escape(document['baseline']['name'])+'</h2><p>'+escape(document['scope'])+'</p><p>Campanhas comparáveis: '+('Sim' if document['comparable'] else 'Não; os contextos diferem')+'</p><pre>'+escape(json.dumps(document['deltas'],ensure_ascii=False,indent=2))+'</pre></article>'
        return render(document['current']).replace('</html>',additional+'</html>')
    rows=''.join('<tr><th>'+escape(LABELS.get(k,k))+'</th><td>'+str(v)+'</td></tr>' for k,v in {**document['counts'],**document['events']}.items())
    rate=document['report_rate'];rate='Sem denominador confirmado' if rate is None else str(round(rate*100,1))+'% dos envios aceitos'
    timing='Nenhum relato medido' if document['mean_report_seconds'] is None else str(document['mean_report_seconds'])+' segundos'
    response='Nenhum atendimento medido' if document['mean_response_seconds'] is None else str(document['mean_response_seconds'])+' segundos'
    people=''
    if 'participants' in document:
        people='<h2>Dados individuais — acesso restrito</h2><ul>'+''.join('<li>'+escape(p['name'])+' · '+escape(p['email'])+' · '+escape(LABELS.get(p['state'],p['state']))+'</li>' for p in document['participants'])+'</ul>'
    return '''<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Server Guardian — treinamento</title><style>body{font:18px/1.6 system-ui;background:#f3f8f7;color:#183b38;max-width:960px;margin:auto;padding:24px}article{background:white;padding:24px;border:1px solid #bfd5cf;border-radius:12px}table{width:100%;border-collapse:collapse}th,td{padding:10px;text-align:left;border-bottom:1px solid #ddd}a{color:#075e52}</style><h1>Treinamento de segurança</h1><article><h2>'''+escape(document['name'])+'</h2><p>Exercício autorizado · '+escape(document['status'])+'</p><table>'+rows+'</table><p>Relatos: '+escape(rate)+'</p><p>Tempo médio até relatar: '+escape(timing)+'</p><p>Tempo médio até atendimento: '+escape(response)+'</p><p>'+escape(document['scope'])+'</p>'+people+'</article></html>'


def export(document,directory):
    # Reuse the private export contract without altering machine-report rendering.
    import os
    from pathlib import Path
    from ..storage import outside_code
    directory=Path(directory).absolute();outside_code(directory);directory.mkdir(mode=0o700,parents=True,exist_ok=False)
    for name,body in [('relatorio.json',json.dumps(document,ensure_ascii=False,indent=2)+'\n'),('relatorio.html',render(document))]:
        fd=os.open(directory/name,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
        with os.fdopen(fd,'w') as stream:stream.write(body);stream.flush();os.fsync(stream.fileno())
    return dict(html=str(directory/'relatorio.html'),json=str(directory/'relatorio.json'))
