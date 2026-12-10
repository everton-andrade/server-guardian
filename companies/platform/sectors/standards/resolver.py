"""Pure resolution of trusted recommendations; never executes system changes."""
from datetime import datetime,timezone
from .policy import digest,validate
from .references import catalog,REFERENCES


def resolve_rules(rules,primary,decisions):
    groups={}
    for rule in rules:groups.setdefault(rule['resource'],[]).append(rule)
    result=[]
    for resource,group in sorted(groups.items()):
        values={digest(r['value']) for r in group}
        mandatory={digest(r['value']) for r in group if r['mandatory']}
        choice=decisions.get(resource)
        selected=[r for r in group if r['source']==choice] if choice else []
        state='ready';effective=group[0]['value'];recommendation=None
        if len(values)>1:
            preferred=[r for r in group if r['source']==primary]
            recommendation=preferred[0]['value'] if preferred else None
            if len(mandatory)>1:state='mandatory_conflict'
            elif not selected or len({digest(r['value']) for r in selected})!=1:state='decision_required'
            elif mandatory and digest(selected[0]['value']) not in mandatory:state='mandatory_conflict'
            else:effective=selected[0]['value']
        result.append(dict(resource=resource,status=state,value=effective if state=='ready' else None,recommendation=recommendation,origins=group,deduplicated=len(group)-len(values)))
    return result


def preview(policy,now=None):
    policy=validate(policy);now=now or datetime.now(timezone.utc)
    c=catalog();sources=[policy['primary'],*policy['additional']]
    rules=[r for r in c['rules'] if r['source'] in sources and r['block'] in policy['blocks']]
    for resource,source in policy['decisions'].items():
        if not any(r['resource']==resource and r['source']==source for r in rules):raise ValueError('Decisão sem recomendação selecionada')
    excluded=[]
    if policy['exceptions']:
        from .exceptions import filter_rules
        rules,excluded=filter_rules(rules,policy['exceptions'],now)
    items=resolve_rules(rules,policy['primary'],policy['decisions'])
    blockers=[]
    if REFERENCES[policy['primary']]['status']!='mapped':blockers.append('primary_reference_unverified')
    if 'sector-obligations' in sources:blockers.append('mandatory_scope_unreviewed')
    if policy['maintenance_window'] is None:blockers.append('maintenance_window_required')
    for item in items:
        item['missing_impacts']=sorted({i for r in item['origins'] for i in r['impacts']}-set(policy['accepted_impacts']))
        if item['status']=='ready' and item['missing_impacts']:item['status']='impact_consent_required'
    pending=[b for b in policy['blocks'] if not any(r['block']==b for r in c['rules'] if r['source'] in sources)]
    result=dict(schema='sg.standards.preview.v1',policy=policy,references={s:REFERENCES[s] for s in sources},items=items,blockers=blockers,pending_blocks=pending,exceptions=excluded,compliance='not_asserted',certified=False)
    result['review_hash']=digest(result)
    return result


def allowed(policy,control,now=None):
    result=preview(policy,now)
    matches=[item for item in result['items'] if any(r['control']==control for r in item['origins'])]
    if result['blockers'] or not matches or any(i['status']!='ready' for i in matches):raise ValueError('Controle bloqueado: revise referências, impactos, conflitos e janela')
    return result
