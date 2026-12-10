"""Effective APT auto-upgrade configuration and observed attempts, never execution."""
import json
from pathlib import Path
import re
import stat
import time

from .diagnostic_queries import Queries

SCALARS={
    'APT::Periodic::Enable':'periodic_enabled',
    'APT::Periodic::Update-Package-Lists':'refresh_interval',
    'APT::Periodic::Unattended-Upgrade':'upgrade_interval',
    'Unattended-Upgrade::Automatic-Reboot':'automatic_reboot',
    'Unattended-Upgrade::Automatic-Reboot-Time':'automatic_reboot_time',
    'Unattended-Upgrade::Automatic-Reboot-WithUsers':'automatic_reboot_with_users',
}
LISTS={'Unattended-Upgrade::Allowed-Origins::':'allowed_origins','Unattended-Upgrade::Origins-Pattern::':'origins_patterns'}


def configuration(text):
    result=dict(periodic_enabled='1',refresh_interval='0',upgrade_interval='0',automatic_reboot='false',
                automatic_reboot_time='now',automatic_reboot_with_users='true',allowed_origins=[],origins_patterns=[])
    observed=[]
    for line in text.splitlines():
        match=re.fullmatch(r'([^\s]+) "([^"\r\n]*)";',line.strip())
        if not match:
            token=line.strip().split(' ',1)[0]
            if token in SCALARS or token in LISTS:raise ValueError('Unparsed effective setting')
            continue
        key,value=match.groups()
        if key in SCALARS:
            if len(value)>128 or any(ord(c)<32 or ord(c)==127 for c in value):raise ValueError('Invalid configuration value')
            result[SCALARS[key]]=value;observed.append(key)
        elif key in LISTS:
            field=LISTS[key]
            if len(value)>256 or len(result[field])>=32:raise ValueError('Origins exceed diagnostic limit')
            result[field].append(value)
    # Defaults are those of apt.systemd.daily / unattended-upgrades; not proof of execution.
    result['observed_keys']=observed
    result['defaults_used']=[key for key in SCALARS if key not in observed]
    result['configured']=None
    enable=result['periodic_enabled'];interval=result['upgrade_interval']
    if enable in ('0','1') and (interval=='always' or re.fullmatch(r'\d{1,5}',interval)):
        result['configured']=enable=='1' and (interval=='always' or int(interval)>0)
    for field in ('automatic_reboot','automatic_reboot_with_users'):
        result[field]={'true':True,'false':False,'1':True,'0':False}.get(result[field].lower())
    if len(json.dumps(result).encode())>6000:raise ValueError('Configuration diagnostic limit')
    return result


def properties(reply,allowed):
    if reply.get('status')!='available' or reply.get('exit_code')!=0:return dict(status='unavailable')
    values={}
    for line in reply['text'].splitlines():
        key,separator,value=line.partition('=')
        if separator and key in allowed:
            if len(value)>256 or any(ord(c)<32 for c in value):raise ValueError('Invalid systemd value')
            values[key]=value
    if values.get('LoadState')!='loaded':return dict(status='unavailable',reason='unit_not_loaded')
    return dict(status='available',values=values)


def stamp(path,now):
    try:
        info=path.lstat()
        if not stat.S_ISREG(info.st_mode):return dict(status='unavailable')
        if info.st_mtime>now+60:return dict(status='unavailable',reason='future_timestamp')
        return dict(status='observed',at=info.st_mtime,age_seconds=max(0,round(now-info.st_mtime)),
                    meaning='APT periodic upgrade stamp; not an independent proof that packages changed')
    except OSError:return dict(status='unavailable')


def observe(query=None,now=None,upgrade_stamp=Path('/var/lib/apt/periodic/upgrade-stamp')):
    query=query or Queries();now=time.time() if now is None else now
    result=dict(schema='sg.update-diagnostics.v1',status='partial',changed=False,
                source='effective_apt_config_and_systemd_observations',window_enforcement='not_verified')
    package=query('unattended_package')
    result['package_installed']=package.get('text','').startswith('ii ') if package.get('status')=='available' and package.get('exit_code') in (0,1) else None
    config=query('apt_config')
    result['configuration']=dict(status='unavailable')
    try:
        if config.get('status')=='available' and config.get('exit_code')==0:
            result['configuration']=dict(status='available',**configuration(config['text']))
        result['timer']=properties(query('upgrade_timer'),{'LoadState','ActiveState','UnitFileState','LastTriggerUSec','NextElapseUSecRealtime'})
        result['last_attempt']=properties(query('upgrade_service'),{'LoadState','ActiveState','Result','ExecMainStatus','ExecMainStartTimestamp','ExecMainExitTimestamp'})
    except (ValueError,KeyError):
        result['timer']=dict(status='unavailable');result['last_attempt']=dict(status='unavailable')
    result['last_periodic_upgrade_stamp']=stamp(upgrade_stamp,now)
    complete=result['package_installed'] is not None and all(result[k]['status']=='available' for k in ('configuration','timer','last_attempt'))
    result['status']='available' if complete else 'partial'
    result['notes']=['Timer ativo e Result=success não comprovam instalação de atualizações: o serviço pode não ter trabalho.',
                     'Uma janela declarada no Controller não configura nem restringe o timer do sistema.',
                     'Somente chaves de configuração permitidas são exportadas; mensagens brutas e configuração de proxy não são retidas.']
    if len(json.dumps(result).encode())>8000:
        result['configuration']=dict(status='unavailable',reason='diagnostic_budget')
        result['status']='partial'
    return result
