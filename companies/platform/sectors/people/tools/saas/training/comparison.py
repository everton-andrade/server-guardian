"""Compare like-for-like campaigns; never invent an overall human security score."""
from .reports import report
from .validation import digest


def compare(training,token,organization,baseline,current):
    before=report(training,token,organization,baseline);after=report(training,token,organization,current)
    with training.scope(token,organization,'compare') as (db,_):
        def cohort(identifier):
            campaign=training.campaign(db,organization,identifier)
            people=[r[0] for r in db.execute('SELECT DISTINCT person_id FROM training_jobs WHERE campaign_id=? ORDER BY person_id',(identifier,))]
            return digest(dict(people=people,kind=campaign['kind'],group=campaign['group_name'],template=campaign['template'],transport=campaign['delivery_mode'],window=campaign['window_days'],runs=campaign['runs']))
        compatible=cohort(baseline)==cohort(current) and not before['erased_jobs'] and not after['erased_jobs']
    deltas={}
    if compatible:
        for key in ('report_rate','mean_report_seconds','mean_response_seconds'):
            a,b=before[key],after[key]
            deltas[key]=round(b-a,4) if a is not None and b is not None else None
    return dict(schema='sg.training.comparison.v1',organization_id=organization,baseline=before,current=after,comparable=bool(compatible),deltas=deltas,
                provisional=any(d['counts'].get(state,0) for d in (before,after) for state in ('queued','dispatching','uncertain','failed')),
                scope='Comparação exige público, modelo, tipo, transporte, janela e rodadas iguais. Aceitação não confirma entrega; amostra pequena e contexto externo limitam conclusões. Não prova redução de ataques.')
