"""Single bounded owner worker; approved schedules only, with uncertain SMTP outcomes."""
from contextlib import contextmanager
import fcntl
import os
from ..models import SaaSError
from ..storage import private_file
from .mail import LocalMail,BeforeSendError
from .validation import integer


@contextmanager
def lock(training):
    path=training.store.directory/'training-worker.lock'
    fd=os.open(path,os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
    try:
        private_file(path)
        try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:raise SaaSError('training_busy','Outro worker ou manutenção de treinamento está em execução.') from None
        yield
    finally:os.close(fd)


def valid_approval(db,campaign):
    return db.execute('''SELECT 1 FROM training_campaigns c JOIN organizations o ON o.id=c.organization_id
        JOIN users u ON u.id=c.approved_by WHERE c.id=? AND c.status='approved' AND o.active=1 AND u.active=1
        AND (u.role='platform_admin' OR (u.organization_id=c.organization_id AND u.role='admin'))''',(campaign,)).fetchone() is not None


def run(training,transport=None,limit=20,organization=None):
    limit=integer(limit,1,50);transport=transport or LocalMail(training.store.directory)
    outcomes=[];now=training.clock()
    with lock(training):
        with training.store.transaction() as db:
            stranded=db.execute('''SELECT j.id,j.transport FROM training_jobs j JOIN training_campaigns c ON c.id=j.campaign_id
                WHERE j.state='dispatching' AND (? IS NULL OR c.organization_id=?)''',(organization,organization)).fetchall()
            for row in stranded:
                safe=row['transport']=='local' and transport.kind=='local'
                db.execute('UPDATE training_jobs SET state=?,error=?,attempts=CASE WHEN ? THEN 0 ELSE attempts END WHERE id=?',('queued' if safe else 'uncertain','interrupted_dispatch',int(safe),row['id']))
            db.execute('''UPDATE training_jobs SET state='skipped',error='expired' WHERE state IN ('queued','failed') AND expires<=?
                AND campaign_id IN (SELECT id FROM training_campaigns WHERE ? IS NULL OR organization_id=?)''',(now,organization,organization))
            rows=db.execute('''SELECT j.id FROM training_jobs j JOIN training_campaigns c ON c.id=j.campaign_id
                JOIN organizations o ON o.id=c.organization_id JOIN users u ON u.id=c.approved_by
                WHERE j.state IN ('queued','failed') AND j.due<=? AND j.attempts<3 AND c.status='approved' AND o.active=1 AND u.active=1
                AND (u.role='platform_admin' OR (u.role='admin' AND u.organization_id=c.organization_id))
                AND c.delivery_mode=? AND (? IS NULL OR c.organization_id=?) ORDER BY j.due,j.id LIMIT ?''',(now,transport.kind,organization,organization,limit*10)).fetchall()
        for row in rows:
            if len(outcomes)>=limit:break
            outcome=dispatch(training,transport,row['id'])
            if outcome is not None:outcomes.append(outcome)
    return dict(status='worker_completed',transport=transport.kind,processed=len(outcomes),items=outcomes,
                scope='Aceitação de mensagem não comprova entrega ou leitura. Resultado SMTP incerto não é reenviado automaticamente.')


def dispatch(training,transport,identifier):
    now=training.clock()
    with training.store.transaction() as db:
        row=db.execute('''SELECT j.*,p.email,p.active AS person_active,c.kind,c.template,c.base_url,c.organization_id,c.status AS campaign_state
            FROM training_jobs j JOIN training_people p ON p.id=j.person_id JOIN training_campaigns c ON c.id=j.campaign_id
            WHERE j.id=?''',(identifier,)).fetchone()
        if row is None:return None
        job=dict(row)
        if job['state'] not in ('queued','failed') or not valid_approval(db,job['campaign_id']):return None
        if job['expires']<=now or not job['person_active']:
            db.execute("UPDATE training_jobs SET state='skipped',error=? WHERE id=?",('expired' if job['expires']<=now else 'participant_inactive',identifier))
            return dict(id=identifier,status='skipped')
        last=db.execute("SELECT max(accepted) FROM training_jobs WHERE person_id=? AND state='accepted'",(job['person_id'],)).fetchone()[0]
        if last is not None and now-last<7*86400:
            db.execute('UPDATE training_jobs SET due=?,error=? WHERE id=?',(last+7*86400,'frequency_limit',identifier))
            return dict(id=identifier,status='deferred')
        daily=db.execute("SELECT count(*) FROM training_jobs j JOIN training_campaigns c ON c.id=j.campaign_id WHERE c.organization_id=? AND j.accepted>?",(job['organization_id'],now-86400)).fetchone()[0]
        if daily>=100:return None
        db.execute("UPDATE training_jobs SET state='dispatching',transport=?,attempts=attempts+1 WHERE id=?",(transport.kind,identifier))
    # A committed dispatch marker makes crashes visible. Recheck approval under the send transaction.
    with training.store.transaction() as db:
        current=db.execute('SELECT j.state,j.expires,p.active FROM training_jobs j JOIN training_people p ON p.id=j.person_id WHERE j.id=?',(identifier,)).fetchone()
        if current is None:return None
        if not valid_approval(db,job['campaign_id']) or not current['active'] or current['expires']<=training.clock():
            db.execute("UPDATE training_jobs SET state='cancelled',error='approval_revoked' WHERE id=?",(identifier,))
            return dict(id=identifier,status='cancelled')
        try:
            receipt=transport.deliver(job)
        except BeforeSendError as exc:
            known={'local_requires_reserved_domain','recipient_not_approved','public_https_required','recipient_refused'}
            error=str(exc) if str(exc) in known else 'rejected_before_submission'
            db.execute("UPDATE training_jobs SET state='failed',error=?,due=? WHERE id=?",(error,now+300,identifier))
            return dict(id=identifier,status='failed')
        except Exception:
            db.execute("UPDATE training_jobs SET state='uncertain',error='submission_result_uncertain' WHERE id=?",(identifier,))
            return dict(id=identifier,status='uncertain')
        db.execute("UPDATE training_jobs SET state='accepted',accepted=?,error=NULL WHERE id=?",(training.clock(),identifier))
        training.service.auth.audit(db,None,job['organization_id'],'training_message_accepted',identifier)
        return dict(id=identifier,status='accepted',receipt=receipt)
