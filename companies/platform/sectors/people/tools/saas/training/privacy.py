"""Bounded retention and real isolated recovery checks; never overwrites live state."""
import hashlib
from pathlib import Path
import tempfile
from ..storage import private_file
from .worker import lock
from .validation import invalid


def remove_mail(training,identifiers):
    root=training.store.directory/'training-mail'
    if not root.exists():return
    from .mail import private_directory
    private_directory(root)
    for identifier in identifiers:
        paths=[root/(identifier+'.eml'),*root.glob('.message-'+identifier+'-*')]
        for path in paths:
            if path.exists() or path.is_symlink():private_file(path);path.unlink()


def forget(training,token,organization,person,confirm=False):
    if confirm is not True:raise invalid('Exclusão exige confirmação explícita.')
    with lock(training),training.scope(token,organization,'forget',True) as (db,actor):
        row=db.execute('SELECT id FROM training_people WHERE id=? AND organization_id=?',(person,organization)).fetchone()
        if row is None:
            from ..models import denied
            raise denied()
        jobs=db.execute('SELECT id,campaign_id FROM training_jobs WHERE person_id=?',(person,)).fetchall()
        remove_mail(training,[r['id'] for r in jobs])
        db.execute('UPDATE training_campaigns SET erased_jobs=erased_jobs+(SELECT count(*) FROM training_jobs WHERE person_id=? AND campaign_id=training_campaigns.id) WHERE organization_id=?',(person,organization))
        db.execute('DELETE FROM training_people WHERE id=?',(person,))
        training.audit(db,actor,organization,'participant_forgotten',person)
        return dict(deleted=True,jobs_removed=len(jobs),scope='Exclusão lógica no estado ativo; backups e cópias exportadas precisam de retenção própria. Não é apagamento forense.')


def purge(training,token,organization,confirm=False):
    if confirm is not True:raise invalid('Retenção exige confirmação explícita.')
    now=training.clock()
    with lock(training),training.scope(token,organization,'purge',True) as (db,actor):
        identifiers=[r['id'] for r in db.execute('''SELECT id FROM training_campaigns WHERE organization_id=?
            AND starts+((runs-1)*interval_days+window_days+retention_days)*86400<=?''',(organization,now))]
        for identifier in identifiers:
            remove_mail(training,[r[0] for r in db.execute('SELECT id FROM training_jobs WHERE campaign_id=?',(identifier,))])
            db.execute('DELETE FROM training_campaigns WHERE id=?',(identifier,))
            training.audit(db,actor,organization,'campaign_purged',identifier)
        return dict(campaigns_removed=len(identifiers),retention_days=90)


def restore_check(training,token):
    from ..recovery_check import restore_check as database_check
    with lock(training):
        # Existing implementation verifies real SQLite restoration and operations/ in isolation.
        result=database_check(training.service,token)
        root=training.store.directory/'training-mail';count=0;manifest=hashlib.sha256()
        if root.exists():
            from .mail import private_directory
            private_directory(root)
            with tempfile.TemporaryDirectory(prefix='guardian-training-mail-restore-') as temporary:
                files=list(root.iterdir())
                if len(files)>1000 or sum(p.lstat().st_size for p in files)>64*1024*1024:raise invalid('Ensaio de mensagens limitado a 1000 arquivos/64 MiB.')
                for path in sorted(files):
                    private_file(path)
                    if path.suffix!='.eml':continue
                    content=path.read_bytes();destination=Path(temporary)/path.name
                    destination.write_bytes(content);destination.chmod(0o600)
                    if hashlib.sha256(destination.read_bytes()).digest()!=hashlib.sha256(content).digest():raise invalid('Restauração da mensagem divergiu.')
                    manifest.update(path.name.encode()+hashlib.sha256(content).digest());count+=1
        result.update(training_mail_restored=count,training_mail_sha256=manifest.hexdigest(),worker_locked=True,
                      scope='SQLite/operations e capturas locais .eml restaurados em cópias isoladas; original preservado. Não é replay de e-mails, restauração ativa, provedor externo ou backup de aplicações.')
        return result
