"""Closed customer policy; no arbitrary commands or imported benchmark claims."""
from zoneinfo import ZoneInfo
import hashlib
import json
from .references import REFERENCES,MODES,BLOCKS,IMPACTS


def digest(value):return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()).hexdigest()


def text(value,limit=512):
    if not isinstance(value,str) or not value.strip() or len(value)>limit or any(ord(c)<32 for c in value):raise ValueError('Use texto limitado, sem comandos ou caracteres de controle')
    return value


def unique(values,allowed):
    if not isinstance(values,list) or any(not isinstance(v,str) or v not in allowed for v in values) or len(set(values))!=len(values):raise ValueError('Seleção inválida ou duplicada')


def template(mode='recommended'):
    if mode not in MODES:raise ValueError('Modo desconhecido')
    m=MODES[mode]
    return dict(schema='sg.customer.security-policy.v1',mode=mode,os='debian:13',role='controller',primary=m['primary'],additional=list(m['additional']),blocks=list(m['blocks']),accepted_impacts=list(m['accepted_impacts']),maintenance_window=None,decisions={},exceptions=[])


def validate(value):
    expected={'schema','mode','os','role','primary','additional','blocks','accepted_impacts','maintenance_window','decisions','exceptions'}
    if not isinstance(value,dict) or set(value)!=expected or value['schema']!='sg.customer.security-policy.v1':raise ValueError('Contrato de política inválido')
    if value['mode'] not in MODES or value['os']!='debian:13' or value['role'] not in ('controller','agent','workstation') or value['primary'] not in REFERENCES:raise ValueError('Modo, SO, papel ou referência inválidos')
    unique(value['additional'],REFERENCES);unique(value['blocks'],BLOCKS);unique(value['accepted_impacts'],IMPACTS)
    if value['primary'] in value['additional'] or not value['blocks']:raise ValueError('Escolha blocos e referências distintas')
    if not isinstance(value['decisions'],dict) or len(value['decisions'])>500 or any(not isinstance(k,str) or len(k)>128 or v not in [value['primary'],*value['additional']] for k,v in value['decisions'].items()):raise ValueError('Decisões de conflito inválidas')
    if not isinstance(value['exceptions'],list) or len(value['exceptions'])>100:raise ValueError('Exceções inválidas')
    from .exceptions import validate_exception
    for record in value['exceptions']:
        validate_exception(record)
        if record['source'] not in [value['primary'],*value['additional']]:raise ValueError('Origem de exceção não selecionada')
    # Reuse the existing role/listener/maintenance contract validation.
    from tools.saas.diagnostic_policy import validate as diagnostic_validate
    diagnostic_validate(dict(schema='sg.machine-diagnostic-policy.v1',role=value['role'],listeners=[],maintenance_window=value['maintenance_window']))
    return json.loads(json.dumps(value,allow_nan=False))


def window_open(window,now):
    if window is None:return False
    if now.tzinfo is None:raise ValueError('Data com timezone necessária')
    current=now.astimezone(ZoneInfo(window['timezone']));minute=current.hour*60+current.minute
    def minutes(value):h,m=map(int,value.split(':'));return h*60+m
    start,end=minutes(window['start']),minutes(window['end'])
    if start<end:return current.weekday() in window['days'] and start<=minute<end
    return (current.weekday() in window['days'] and minute>=start) or ((current.weekday()-1)%7 in window['days'] and minute<end)
