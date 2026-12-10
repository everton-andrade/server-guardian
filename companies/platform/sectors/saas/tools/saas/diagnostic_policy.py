"""Approved diagnostic expectations. Policies never configure updates or firewall."""
from datetime import datetime
import ipaddress
import json
import re
from zoneinfo import ZoneInfo,ZoneInfoNotFoundError

from .models import SaaSError
from .remote_adapter import encode

ROLES={'controller':'Controller','agent':'Agent','workstation':'Estação'}


def validate(document):
    if not isinstance(document,dict) or set(document)!={'schema','role','listeners','maintenance_window'} or document['schema']!='sg.machine-diagnostic-policy.v1':
        raise SaaSError('invalid_input','Política inválida; use o modelo documentado.')
    if not isinstance(document['role'],str) or document['role'] not in ROLES or not isinstance(document['listeners'],list) or len(document['listeners'])>64:
        raise SaaSError('invalid_input','Papel ou lista de portas inválidos.')
    for rule in document['listeners']:
        if not isinstance(rule,dict) or not {'protocol','port','addresses'}<=rule.keys() or set(rule)-{'protocol','port','addresses','service','interface'}:
            raise SaaSError('invalid_input','Regra de listener inválida.')
        if rule['protocol'] not in ('tcp','udp') or type(rule['port']) is not int or not 1<=rule['port']<=65535:
            raise SaaSError('invalid_input','Protocolo ou porta inválidos.')
        if not isinstance(rule['addresses'],list) or not 1<=len(rule['addresses'])<=16:raise SaaSError('invalid_input','Informe endereços/CIDRs esperados.')
        try:
            for address in rule['addresses']:
                if not isinstance(address,str) or len(address)>80:raise ValueError()
                if address!='*':ipaddress.ip_network(address,strict=False)
        except (ValueError,TypeError):raise SaaSError('invalid_input','Endereço/CIDR inválido.') from None
        if 'service' in rule and (not isinstance(rule['service'],str) or not re.fullmatch(r'[A-Za-z0-9_.@:-]{1,100}\.service',rule['service'])):
            raise SaaSError('invalid_input','Use o nome exato de uma unidade .service.')
        if 'interface' in rule and (not isinstance(rule['interface'],str) or not re.fullmatch(r'[A-Za-z0-9_.:@-]{1,64}',rule['interface'])):
            raise SaaSError('invalid_input','Interface inválida.')
    window=document['maintenance_window']
    if window is not None:
        if not isinstance(window,dict) or set(window)!={'timezone','days','start','end'}:raise SaaSError('invalid_input','Janela de manutenção inválida.')
        if not isinstance(window['days'],list) or not window['days'] or len(window['days'])>7 or any(type(d) is not int or not 0<=d<=6 for d in window['days']) or len(set(window['days']))!=len(window['days']):
            raise SaaSError('invalid_input','Dias devem ser únicos: segunda=0 até domingo=6.')
        try:
            if not isinstance(window['timezone'],str) or len(window['timezone'])>80:raise ValueError()
            ZoneInfo(window['timezone'])
            for key in ('start','end'):
                if not isinstance(window[key],str) or not re.fullmatch(r'\d{2}:\d{2}',window[key]):raise ValueError()
                datetime.strptime(window[key],'%H:%M')
            if window['start']==window['end']:raise ValueError()
        except (ValueError,ZoneInfoNotFoundError):raise SaaSError('invalid_input','Fuso/horário inválido; início e fim devem ser diferentes.') from None
    if len(encode(document).encode())>16000:raise SaaSError('invalid_input','Política acima de 16 KB.')
    return json.loads(encode(document))


def address_matches(address,rule):
    if '*' in rule['addresses']:return True
    if address=='*':return False
    actual=ipaddress.ip_address(address)
    return any(actual in ipaddress.ip_network(value,strict=False) for value in rule['addresses'] if ipaddress.ip_network(value,strict=False).version==actual.version)


def assess_listeners(observation,policy):
    if not isinstance(observation,dict) or observation.get('status') not in ('available','partial'):
        return dict(status='unknown',items=[],internet_exposure='not_verified')
    result=[]
    items=observation.get('items',[])
    malformed=False
    if not isinstance(items,list) or len(items)>64:return dict(status='unknown',items=[],internet_exposure='not_verified')
    for listener in items:
        try:
            if not isinstance(listener,dict) or listener.get('protocol') not in ('tcp','udp') or type(listener.get('port')) is not int or not 1<=listener['port']<=65535:raise ValueError()
            if listener['address']!='*':ipaddress.ip_address(listener['address'])
            if not isinstance(listener.get('units',[]),list) or len(listener.get('units',[]))>8 or any(not isinstance(u,str) for u in listener.get('units',[])):raise ValueError()
        except (ValueError,TypeError,KeyError):
            malformed=True;continue
        candidates=[r for r in (policy['listeners'] if policy else []) if (r['protocol'],r['port'])==(listener['protocol'],listener['port']) and address_matches(listener['address'],r)]
        verdict='unexpected' if policy else 'unknown'
        reason='Porta/endereço não autorizado para o papel declarado.' if policy else 'Defina papel e lista de portas esperadas antes de avaliar.'
        for rule in candidates:
            if 'interface' in rule:
                if not listener.get('interface'):verdict='unknown';reason='Interface não confirmada.';continue
                if listener['interface']!=rule['interface']:continue
            if 'service' in rule:
                if listener.get('service_coverage')!='available':verdict='unknown';reason='Associação completa de processo e serviço indisponível.';continue
                if set(listener.get('units',[]))!={rule['service']}:continue
            verdict='expected';reason='Dentro da lista aprovada; não comprova segurança ou exposição externa.';break
        result.append({**listener,'verdict':verdict,'reason':reason})
    status='policy_required' if policy is None else 'attention' if any(r['verdict']=='unexpected' for r in result) else 'unknown' if malformed or observation.get('status')!='available' or observation.get('truncated') or any(r['verdict']=='unknown' for r in result) else 'within_policy'
    return dict(status=status,items=result,internet_exposure='not_verified',truncated=bool(observation.get('truncated')))


def assess_updates(maintenance,policy):
    def mapping(value):return value if isinstance(value,dict) else {}
    automatic=mapping(mapping(maintenance).get('automatic_updates'))
    config=mapping(automatic.get('configuration'))
    timer=mapping(mapping(automatic.get('timer')).get('values'))
    attempt=mapping(mapping(automatic.get('last_attempt')).get('values'))
    issues=[]
    if automatic.get('package_installed') is False:issues.append('unattended_package_missing')
    if automatic.get('status')!='available':issues.append('automatic_updates_partial')
    if config.get('configured') is False:issues.append('automatic_updates_not_configured')
    if config.get('configured') is None:issues.append('automatic_updates_configuration_unknown')
    if timer.get('UnitFileState')!='enabled':issues.append('automatic_updates_timer_boot_unknown')
    if timer.get('ActiveState')!='active':issues.append('automatic_updates_timer_not_confirmed')
    if attempt.get('Result') not in (None,'success') or attempt.get('ExecMainStatus') not in (None,'','0'):issues.append('automatic_updates_attempt_failed')
    if not attempt.get('ExecMainStartTimestamp'):issues.append('automatic_updates_last_attempt_unknown')
    if config.get('automatic_reboot') is True:issues.append('automatic_reboot_enabled')
    window=policy['maintenance_window'] if policy else None
    if window is None:issues.append('maintenance_window_missing')
    return dict(status='attention' if issues else 'observed',issues=issues,approved_window=window,window_enforcement='not_verified',
                guidance='Diagnóstico somente leitura. Janela declarada não restringe o timer; revise a configuração antes de ativar atualizações ou reinícios automáticos.')


class Policies:
    def __init__(self,machines):self.machines=machines;self.service=machines.service

    def get(self,token,organization,machine):
        with self.service._operation(token,'machine_policy_read') as (db,actor):
            self.machines.row(db,actor,organization,machine)
            row=db.execute('SELECT * FROM machine_diagnostic_policies WHERE machine_id=?',(machine,)).fetchone()
            return dict(machine_id=machine,policy=json.loads(row['body']) if row else None,revision=row['revision'] if row else None,updated=row['updated'] if row else None)

    def set(self,token,organization,machine,document):
        document=validate(document)
        with self.service._operation(token,'machine_policy_update') as (db,actor):
            self.machines.scope(db,actor,organization,True,True);self.machines.row(db,actor,organization,machine)
            db.execute('INSERT INTO machine_diagnostic_policy_history(machine_id,body,actor,at) VALUES (?,?,?,?)',(machine,encode(document),actor.id,self.service.auth.clock()))
            revision=db.execute('SELECT last_insert_rowid()').fetchone()[0]
            db.execute('INSERT INTO machine_diagnostic_policies VALUES (?,?,?,?) ON CONFLICT(machine_id) DO UPDATE SET body=excluded.body,revision=excluded.revision,updated=excluded.updated',(machine,encode(document),revision,self.service.auth.clock()))
            self.service.auth.audit(db,actor.id,organization,'machine_diagnostic_policy_updated',machine)
        return self.get(token,organization,machine)


def summary(db,row,inventory):
    policy_row=db.execute('SELECT body,revision FROM machine_diagnostic_policies WHERE machine_id=?',(row['id'],)).fetchone()
    policy=json.loads(policy_row['body']) if policy_row else None
    from .access_review import assess_access,assess_integrity
    access=assess_access(inventory.get('access_diagnostics'))
    last=db.execute('SELECT at,request_id FROM machine_access_checks WHERE machine_id=? ORDER BY at DESC,rowid DESC LIMIT 1',(row['id'],)).fetchone()
    access['last_agent_session_check']=dict(last) if last else None
    return dict(access=access,integrity=assess_integrity(inventory.get('integrity_diagnostics')),role=policy['role'] if policy else 'unspecified',policy_revision=policy_row['revision'] if policy_row else None,
                updates=assess_updates(inventory.get('maintenance',{}),policy),listeners=assess_listeners(inventory.get('listener_diagnostics'),policy))
