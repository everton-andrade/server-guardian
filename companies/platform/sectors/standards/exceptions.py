"""Recorded exceptions remain unmet requirements, never compliance evidence."""
from datetime import datetime
from .policy import text


def timestamp(value):
    text(value,64)
    try:result=datetime.fromisoformat(value.replace('Z','+00:00'))
    except ValueError:raise ValueError('Data ISO-8601 inválida') from None
    if result.tzinfo is None:raise ValueError('Data deve incluir timezone')
    return result


def validate_exception(record):
    keys={'source','resource','reason','owner','reviewer','approved_at','expires_at','compensating_controls'}
    if not isinstance(record,dict) or set(record)!=keys:raise ValueError('Contrato de exceção inválido')
    for key in ('source','resource','owner','reviewer'):text(record[key],128)
    text(record['reason'],2000)
    controls=record['compensating_controls']
    if not isinstance(controls,list) or not 1<=len(controls)<=20:raise ValueError('Registre controles compensatórios')
    for control in controls:text(control,512)
    if timestamp(record['expires_at'])<=timestamp(record['approved_at']):raise ValueError('Validade da exceção inválida')
    return record


def filter_rules(rules,exceptions,now):
    excluded=[];remaining=list(rules);seen=set()
    for record in exceptions:
        validate_exception(record);key=(record['source'],record['resource'])
        if key in seen:raise ValueError('Exceção duplicada')
        seen.add(key)
        if not timestamp(record['approved_at'])<=now<timestamp(record['expires_at']):raise ValueError('Exceção vencida ou ainda não aprovada; aplicação bloqueada')
        matches=[r for r in remaining if (r['source'],r['resource'])==key]
        if not matches:raise ValueError('Exceção sem recomendação selecionada')
        if any(r['mandatory'] for r in matches):raise ValueError('Obrigação mandatória não pode ser dispensada')
        remaining=[r for r in remaining if r not in matches]
        excluded.append(dict(record=record,status='excepted_not_compliant',rules=matches))
    return remaining,excluded
