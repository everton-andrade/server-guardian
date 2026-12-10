"""Real isolated restore rehearsal of this Controller's SQLite and workspaces only."""
from contextlib import ExitStack,closing
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import stat
import tempfile
import time

from .models import SaaSError
from .rollouts import Rollouts
from .machines import Machines


def fingerprint(db,progress=lambda:None):
    digest=hashlib.sha256();count=0
    for name,sql in db.execute("SELECT name,sql FROM sqlite_master WHERE type='table' ORDER BY name"):
        digest.update(json.dumps([name,sql]).encode())
        identifier='"'+name.replace('"','""')+'"'
        columns=[r[1] for r in db.execute('PRAGMA table_info('+identifier+')')]
        order=','.join('"'+c.replace('"','""')+'"' for c in columns)
        for row in db.execute('SELECT * FROM '+identifier+' ORDER BY '+order):
            values=[{'blob_hex':v.hex()} if isinstance(v,bytes) else v for v in row]
            digest.update(json.dumps(values,ensure_ascii=True,separators=(',',':')).encode());count+=1
            if count%1000==0:progress()
    return digest.hexdigest(),count


def private_db(path):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600);os.close(fd)


def restore_check(service,token):
    start=time.monotonic();limit=64*1024*1024
    with service._operation(token,'controller_restore_check') as (db,actor),ExitStack() as locks:
        service._platform(actor)
        flow=Rollouts(Machines(service))
        organizations=[r[0] for r in db.execute('SELECT id FROM organizations ORDER BY id')]
        for organization in organizations:locks.enter_context(flow.lock(organization))
        if db.execute("SELECT 1 FROM machine_operations WHERE status='planning' OR status LIKE 'dispatching_%' LIMIT 1").fetchone():
            raise SaaSError('operation_busy','Reconcilie operações interrompidas antes do ensaio de restauração.')
        files=[];total=service.store.path.stat().st_size
        for path in flow.root.rglob('*'):
            info=path.lstat()
            if stat.S_ISLNK(info.st_mode) or (stat.S_ISREG(info.st_mode) and info.st_nlink!=1):raise SaaSError('unsafe_state','Ensaio recusado: links no workspace.')
            if stat.S_ISDIR(info.st_mode):continue
            if not stat.S_ISREG(info.st_mode):raise SaaSError('unsafe_state','Objeto inesperado no workspace.')
            if path.suffix=='.lock':continue
            files.append(path);total+=info.st_size
            if len(files)>1024 or total>limit:raise SaaSError('state_too_large','Ensaio limitado a 64 MiB/1024 arquivos; use procedimento de backup dedicado.')
        if total>limit:raise SaaSError('state_too_large','Banco excede o limite do ensaio.')
        def progress(*args):
            if time.monotonic()-start>10:raise SaaSError('test_timeout','Ensaio excedeu o prazo; o estado original foi preservado.')
        with tempfile.TemporaryDirectory(prefix='guardian-restore-') as temporary:
            directory=Path(temporary);snapshot=directory/'snapshot.sqlite';restored=directory/'restored.sqlite'
            private_db(snapshot);private_db(restored)
            uri=service.store.path.resolve().as_uri()+'?mode=ro'
            with closing(sqlite3.connect(uri,uri=True)) as source,closing(sqlite3.connect(snapshot)) as target:source.backup(target,pages=128,progress=progress)
            with closing(sqlite3.connect(snapshot)) as source,closing(sqlite3.connect(restored)) as target:
                source.backup(target,pages=128,progress=progress)
                if target.execute('PRAGMA integrity_check').fetchone()!=('ok',) or target.execute('PRAGMA foreign_key_check').fetchone() is not None:raise SaaSError('restore_failed','Integridade do banco restaurado não confirmada.')
                before,rows=fingerprint(source,progress);after,after_rows=fingerprint(target,progress)
                if (before,rows)!=(after,after_rows):raise SaaSError('restore_failed','Dados restaurados não correspondem ao snapshot.')
            restored_state=directory/'restored-state';restored_state.mkdir(mode=0o700)
            restored.rename(restored_state/'saas.sqlite3')
            from .service import SaaS
            checked=SaaS(restored_state,clock=service.auth.clock)
            if checked.whoami(token)['id']!=actor.id:raise SaaSError('restore_failed','Conta não corresponde ao snapshot restaurado.')
            manifest=hashlib.sha256()
            for path in sorted(files):
                progress();relative=path.relative_to(flow.root);destination=directory/'workspaces'/relative
                destination.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
                fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
                with os.fdopen(fd,'rb') as source:
                    info=os.fstat(source.fileno())
                    if not stat.S_ISREG(info.st_mode) or info.st_nlink!=1:raise SaaSError('unsafe_state','Workspace mudou durante o ensaio.')
                    with destination.open('xb') as target:shutil.copyfileobj(source,target,1024*1024)
                destination.chmod(0o600)
                a=hashlib.sha256(path.read_bytes()).digest();b=hashlib.sha256(destination.read_bytes()).digest()
                if a!=b:raise SaaSError('restore_failed','Workspace mudou durante o ensaio.')
                manifest.update(str(relative).encode()+b)
        service.auth.audit(db,actor.id,None,'controller_restore_checked','isolated_copy')
    return dict(status='restored_in_isolation',database_rows=rows,database_sha256=after,workspace_files=len(files),workspace_sha256=manifest.hexdigest(),
                duration_seconds=round(time.monotonic()-start,3),original_overwritten=False,temporary_copies_removed=True,restored_account_read_verified=True,
                scope='SQLite SaaS e arquivos de operations/ em cópia isolada, sob locks do CLI. Não inclui identidades externas, dados de aplicações, backups dos Agents, boot ou teste funcional das aplicações. Pare ferramentas externas que escrevam diretamente nos workspaces.')
