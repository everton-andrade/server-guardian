"""Minimal representative-environment contract; no credentials or execution hooks."""
import re


def _text(value,pattern,maximum):
    if not isinstance(value,str) or len(value)>maximum or not re.fullmatch(pattern,value):raise ValueError('Invalid profile field')
    return value


def validate_profile(value):
    if not isinstance(value,dict) or set(value)!={'schema','os','role','packages','services'} or value['schema']!='sg.lab.profile.v1':raise ValueError('Invalid profile schema')
    system=value['os']
    if not isinstance(system,dict) or set(system)!={'id','version','architecture','kernel'}:raise ValueError('Invalid OS profile')
    if system['id'] not in ('debian','ubuntu','rocky'):raise ValueError('Unknown distribution')
    _text(system['version'],r'[0-9][0-9.]{0,15}',16)
    _text(system['architecture'],r'[a-zA-Z0-9_-]{1,24}',24)
    _text(system['kernel'],r'[0-9][a-zA-Z0-9.+_~-]{0,79}',80)
    if value['role'] not in ('controller','agent','workstation','database','application'):raise ValueError('Unknown machine role')
    packages=value['packages'];services=value['services']
    if not isinstance(packages,list) or len(packages)>200 or not isinstance(services,list) or len(services)>100:raise ValueError('Profile exceeds limits')
    for package in packages:
        if not isinstance(package,dict) or set(package)!={'name','version'}:raise ValueError('Invalid package entry')
        _text(package['name'],r'[a-z0-9][a-z0-9.+:_-]{0,99}',100)
        _text(package['version'],r'[0-9][a-zA-Z0-9.+:~_-]{0,99}',100)
    for service in services:
        if not isinstance(service,dict) or set(service)!={'name','expected_state'}:raise ValueError('Invalid service entry')
        _text(service['name'],r'[a-zA-Z0-9][a-zA-Z0-9_.@-]{0,99}\.service',108)
        if service['expected_state'] not in ('active','inactive'):raise ValueError('Invalid expected service state')
    return dict(schema='sg.lab.profile.checked.v1',profile=value,provenance='client_declared',assurance='representative_only',
                caveat='Perfil revisável, não clone exato, coleta automática ou prova de ausência de segredos inseridos intencionalmente em campos permitidos. Não executa comandos nem comprova saúde de aplicações.')
