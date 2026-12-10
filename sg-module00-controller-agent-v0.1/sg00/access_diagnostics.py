"""Effective SSH context and observed sudo listings. Never changes access."""
import ipaddress
import json
import os
from pathlib import Path
import re
import stat

from .diagnostic_queries import Queries

CONTEXT=Path('/etc/server-guardian/ssh-diagnostic-context.json')
SSH_KEYS={'permitrootlogin','passwordauthentication','kbdinteractiveauthentication','pubkeyauthentication',
          'authenticationmethods','permitemptypasswords','usepam','allowusers','denyusers','allowgroups','denygroups'}


def validate_context(value):
    if not isinstance(value,dict) or set(value)!={'user','host','addr','laddr','lport'}:raise ValueError('Invalid SSH context')
    if not isinstance(value['user'],str) or not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_.-]{0,63}[$]?',value['user']):raise ValueError('Invalid SSH user')
    if not isinstance(value['host'],str) or not re.fullmatch(r'[A-Za-z0-9.-]{1,253}',value['host']):raise ValueError('Invalid SSH host')
    if type(value['lport']) is not int or not 1<=value['lport']<=65535:raise ValueError('Invalid SSH port')
    for key in ('addr','laddr'):
        if not isinstance(value[key],str):raise ValueError('SSH addresses must be strings')
        ipaddress.ip_address(value[key])
    return dict(value)


def configured_context(path=CONTEXT):
    try:
        info=path.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_uid!=0 or info.st_mode & 0o022 or info.st_size>2048:raise ValueError('Untrusted context file')
        return validate_context(json.loads(path.read_text())),'root_configuration'
    except FileNotFoundError:return None,'default_only'
    except (OSError,ValueError,UnicodeError):return None,'unavailable'


def ssh_config(reply):
    if reply.get('status')!='available' or reply.get('exit_code')!=0:return dict(status='unavailable',values={})
    values={}
    for line in reply.get('text','').splitlines():
        key,sep,value=line.partition(' ')
        if key in SSH_KEYS and sep:
            if len(value)>512 or any(ord(c)<32 for c in value):return dict(status='partial',values={})
            values[key]=value
    required={'permitrootlogin','passwordauthentication','kbdinteractiveauthentication','pubkeyauthentication','authenticationmethods'}
    return dict(status='available' if required<=values.keys() else 'partial',values=values)


def accounts(root=Path('/etc')):
    users=[];groups={}
    for file in ('passwd','group'):
        with (root/file).open() as stream:body=stream.read(65537)
        if len(body)>65536:raise ValueError('Account inventory limit')
        if file=='group':
            for line in body.splitlines():
                fields=line.split(':')
                if len(fields)==4 and fields[2].isdigit():groups[int(fields[2])]=dict(name=fields[0],members=fields[3].split(',') if fields[3] else [])
        else:
            for line in body.splitlines():
                fields=line.split(':')
                if len(fields)!=7 or not fields[2].isdigit() or not fields[3].isdigit():raise ValueError('Malformed account row')
                if not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_.-]{0,63}[$]?',fields[0]):raise ValueError('Unsupported account name')
                users.append(dict(name=fields[0],uid=int(fields[2]),gid=int(fields[3]),interactive_shell=fields[6] not in ('/usr/sbin/nologin','/sbin/nologin','/bin/false','')))
    result=[]
    for user in users:
        memberships=sorted(g['name'] for gid,g in groups.items() if gid==user['gid'] or user['name'] in g['members'])
        result.append(dict(**user,admin_group=any(g in ('sudo','wheel') for g in memberships),groups=memberships[:8],groups_truncated=len(memberships)>8))
    return result


def sudo_listing(reply):
    if reply.get('status')!='available':return dict(status='unknown',allowed=None)
    text=reply.get('text','')
    if reply.get('exit_code')==1 and 'not allowed to run sudo' in text:return dict(status='observed',allowed=False)
    if reply.get('exit_code')!=0 or 'may run the following commands' not in text:return dict(status='unknown',allowed=None)
    broad=bool(re.search(r'^\s*\(ALL(?:\s*:\s*ALL)?\)\s*(?:NOPASSWD:\s*)?ALL\s*$',text,re.M))
    return dict(status='observed',allowed=True,nopasswd_tag_observed='NOPASSWD:' in text,unrestricted_rule_observed=broad,
                meaning='Observed sudo -l listing, not a complete independent sudoers interpreter')


def observe(query=None,context=None,root=Path('/etc')):
    query=query or Queries(seconds=2)
    if context is None:context,source=configured_context()
    else:context=validate_context(context);source='explicit_local_context'
    syntax=query('sshd_syntax');sudo_syntax=query('sudo_syntax')
    reply=query.ssh_context(context) if context is not None else query('sshd_config')
    ssh=ssh_config(reply);ssh.update(context=context,context_source=source,match_context_verified=context is not None and ssh['status']=='available',
                                  syntax_valid=True if syntax.get('status')=='available' and syntax.get('exit_code')==0 else None)
    result=dict(schema='sg.access-diagnostics.v1',status='partial',ssh=ssh,accounts=[],sudo=[],truncated=False,
                sudoers_syntax_valid=True if sudo_syntax.get('status')=='available' and sudo_syntax.get('exit_code')==0 else None,
                changed=False,notes=['Grupo sudo/wheel não equivale ao conjunto completo de privilégios efetivos.',
                                     'sshd -T sem -C não comprova todas as regras Match; uma configuração observada não comprova login real.',
                                     'Não houve mudança de SSH, sudoers ou concessão de privilégios.'])
    try:rows=accounts(root)
    except (OSError,ValueError,UnicodeError):return result
    rows.sort(key=lambda u:(not (u['uid']==0 or u['admin_group']),not u['interactive_shell'],u['name']))
    result['accounts_total']=len(rows);result['accounts']=rows[:16];result['truncated']=len(rows)>16 or any(u['groups_truncated'] for u in rows)
    for user in rows[:16]:
        if hasattr(query,'deadline_expired') and query.deadline_expired():break
        result['sudo'].append(dict(user=user['name'],**sudo_listing(query.sudo_user(user['name']))))
    complete=not result['truncated'] and ssh['match_context_verified'] and ssh['syntax_valid'] and result['sudoers_syntax_valid'] and len(result['sudo'])==len(rows) and all(s['status']=='observed' for s in result['sudo'])
    result['status']='available' if complete else 'partial'
    while len(json.dumps(result).encode())>6500 and (result['accounts'] or result['sudo']):
        result['truncated']=True;result['status']='partial'
        if result['sudo']:result['sudo'].pop()
        else:result['accounts'].pop()
    return result
