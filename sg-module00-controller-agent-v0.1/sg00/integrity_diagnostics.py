"""Critical file metadata/hashes and actual visible journal boots. No raw secrets."""
import hashlib
import json
import os
from pathlib import Path
import re
import stat

from .diagnostic_queries import Queries

FIXED=('passwd','group','shadow','gshadow','sudoers','ssh/sshd_config')
DIRECTORIES=('sudoers.d','ssh/sshd_config.d','pam.d')


def record(root,name,shadow_gid=None):
    path=root/name;item=dict(path='/etc/'+name,status='unknown',sha256=None)
    try:
        info=path.lstat()
        item.update(uid=info.st_uid,gid=info.st_gid,mode=oct(stat.S_IMODE(info.st_mode)),size=info.st_size)
        if stat.S_ISLNK(info.st_mode):return dict(item,status='attention',reason='symlink_not_followed')
        directory=stat.S_ISDIR(info.st_mode)
        if not directory and not stat.S_ISREG(info.st_mode):return dict(item,status='attention',reason='unexpected_type')
        secret=name in ('shadow','gshadow')
        maximum=0o755 if directory else 0o640 if secret else 0o440 if name=='sudoers' or name.startswith('sudoers.d/') else 0o644
        allowed_gids=(0,shadow_gid) if secret else (0,)
        safe=info.st_uid==0 and info.st_gid in allowed_gids and not stat.S_IMODE(info.st_mode) & ~maximum
        item.update(status='observed' if safe else 'attention',reason='metadata_within_baseline' if safe else 'owner_or_mode_outside_baseline')
        # Never hash or expose shadow/gshadow contents. Metadata is sufficient for this check.
        if secret or directory:return item
        fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
        try:
            before=os.fstat(fd)
            if not stat.S_ISREG(before.st_mode) or (before.st_dev,before.st_ino)!=(info.st_dev,info.st_ino):raise ValueError('File changed')
            raw=os.read(fd,131073);after=os.fstat(fd)
        finally:os.close(fd)
        if len(raw)>131072:return dict(item,status='partial',reason='hash_size_limit')
        attributes=lambda s:(s.st_ino,s.st_dev,s.st_mode,s.st_uid,s.st_gid,s.st_size,s.st_mtime_ns)
        if attributes(before)!=attributes(after):return dict(item,status='partial',reason='changed_during_read')
        item['sha256']=hashlib.sha256(raw).hexdigest()
    except FileNotFoundError:item.update(status='missing',reason='not_present')
    except (OSError,ValueError):item.update(status='partial',reason='metadata_or_hash_unavailable')
    return item


def journal(reply,config,boot_path):
    result=dict(status='unknown',previous_boot_visible=None,current_boot_id=None,configured_storage=None,
                meaning='Visible previous-boot journal is evidence of retained logs, not a new reboot test or proof of completeness')
    try:
        value=boot_path.read_text().strip()
        if re.fullmatch(r'[0-9a-f-]{36}',value):result['current_boot_id']=value
    except OSError:pass
    if config.get('status')=='available' and config.get('exit_code')==0:
        section=None
        for raw in config.get('text','').splitlines():
            line=raw.strip()
            if line.startswith('['):section=line
            elif section=='[Journal]' and re.fullmatch(r'Storage\s*=\s*(auto|persistent|volatile|none)',line):result['configured_storage']=line.split('=',1)[1].strip()
    if reply.get('status')!='available' or reply.get('exit_code')!=0:return result
    rows=[]
    for line in reply.get('text','').splitlines():
        match=re.match(r'\s*(-?\d+)\s+([0-9a-f]{32})\s+',line)
        if match:rows.append((int(match[1]),match[2]))
    # Empty or permission-limited output cannot prove logs were lost.
    if rows:
        current=(result['current_boot_id'] or '').replace('-','')
        result.update(status='observed',previous_boot_visible=any(index<0 and boot!=current for index,boot in rows),visible_boots=len(rows))
    return result


def observe(query=None,root=Path('/etc'),boot_path=Path('/proc/sys/kernel/random/boot_id')):
    query=query or Queries(seconds=1)
    shadow_gid=None
    try:
        import grp
        shadow_gid=grp.getgrnam('shadow').gr_gid
    except KeyError:pass
    names=list(FIXED);truncated=False
    for name in DIRECTORIES:
        names.append(name)
        try:
            entries=sorted((root/name).iterdir(),key=lambda p:p.name)
            for entry in entries:
                if len(names)>=32:truncated=True;break
                if not re.fullmatch(r'[A-Za-z0-9_.-]{1,100}',entry.name):truncated=True;continue
                names.append(name+'/'+entry.name)
        except OSError:pass
    files=[record(root,name,shadow_gid) for name in names]
    result=dict(schema='sg.integrity-diagnostics.v1',status='partial' if truncated or any(f['status'] in ('partial','unknown','missing') for f in files) else 'observed',
                files=files,truncated=truncated,attention_count=sum(f['status']=='attention' for f in files),
                journal=journal(query('journal_boots'),query('journal_config'),boot_path),changed=False,
                notes=['Baseline Debian de dono/modo; ACLs, capacidades, permissões efetivas de diretórios ancestrais e todos os arquivos do sistema não foram auditados.',
                       'Hash identifica mudança; não comprova que o conteúdo é legítimo. Conteúdo de shadow/gshadow nunca é lido ou exportado.'])
    while len(json.dumps(result).encode())>7000 and result['files']:
        result['files'].pop();result['truncated']=True;result['status']='partial'
    return result
