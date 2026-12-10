"""Capability-limited educational interactions; GET never counts as a human click."""
import secrets
from ..authentication import token_hash
from ..models import denied

LESSON='Confira remetente e contexto. Confirme pedidos sensíveis por um canal já conhecido. Nunca forneça senhas ou códigos. Relate suspeitas cedo: o objetivo é aprender, sem punição automática.'
ANSWER='canal_conhecido'


class Exercises:
    def __init__(self,training,organization=None,origin=None):self.training=training;self.organization=organization;self.origin=origin

    def _job(self,db,capability):
        row=db.execute('''SELECT j.id,j.campaign_id,j.expires,c.kind,c.status,c.organization_id,c.base_url,o.active AS organization_active,p.active AS person_active
            FROM training_jobs j JOIN training_campaigns c ON c.id=j.campaign_id JOIN organizations o ON o.id=c.organization_id
            JOIN training_people p ON p.id=j.person_id WHERE j.token_hash=? AND j.state='accepted' ''',(token_hash(capability),)).fetchone()
        if row is None or row['expires']<=self.training.clock() or row['status']!='approved' or not row['organization_active'] or not row['person_active']:
            raise denied()
        if (self.organization is not None and row['organization_id']!=self.organization) or (self.origin is not None and row['base_url']!=self.origin):raise denied()
        return dict(row)

    def visit(self,capability):
        with self.training.store.transaction() as db:
            job=self._job(db,capability);now=self.training.clock()
            db.execute("INSERT OR IGNORE INTO training_events VALUES (?,'visit_unclassified',?)",(job['id'],now))
            db.execute('DELETE FROM training_challenges WHERE expires<=?',(now,))
            # Bounded nonce set: scanners cannot create an unbounded per-link state.
            db.execute('''DELETE FROM training_challenges WHERE job_id=? AND hash NOT IN
                (SELECT hash FROM training_challenges WHERE job_id=? ORDER BY expires DESC,hash LIMIT 4)''',(job['id'],job['id']))
            nonce=secrets.token_urlsafe(32)
            db.execute('INSERT INTO training_challenges VALUES (?,?,?)',(token_hash(nonce),job['id'],now+600))
            return dict(kind=job['kind'],nonce=nonce,lesson=LESSON)

    def act(self,capability,nonce,action,answer=None):
        if action not in ('interact','report','learn'):raise denied()
        with self.training.store.transaction() as db:
            job=self._job(db,capability);now=self.training.clock()
            challenge=db.execute('SELECT 1 FROM training_challenges WHERE hash=? AND job_id=? AND expires>?',(token_hash(nonce),job['id'],now)).fetchone()
            if challenge is None:raise denied()
            db.execute('DELETE FROM training_challenges WHERE hash=?',(token_hash(nonce),))
            kind={'interact':'interaction','report':'reported','learn':'learned'}[action]
            if action=='learn' and answer!=ANSWER:kind='quiz_attempt'
            db.execute('INSERT OR IGNORE INTO training_events VALUES (?,?,?)',(job['id'],kind,now))
            return dict(status=kind,exercise=True,lesson=LESSON,feedback='Resposta correta.' if kind=='learned' else 'Confirme por um canal conhecido e relate suspeitas.',identity_scope='Ação associada ao link; não autentica a pessoa e pode incluir automação.')
