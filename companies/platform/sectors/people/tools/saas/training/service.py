"""Campaign lifecycle and immutable audience approval using existing SaaS roles."""
from contextlib import contextmanager
import secrets
import json
from uuid import uuid4
from ..models import denied
from ..authentication import token_hash
from . import schema,validation as v


class Training:
    def __init__(self,service):
        self.service=service
        self.store=service.store
        self.clock=service.auth.clock
        schema.initialize(self.store)

    @contextmanager
    def scope(self,token,organization,action,admin=False):
        with self.service._operation(token,'training_'+action) as (db,actor):
            org=self.service._organization(db,actor,organization)
            if not org['active']:raise denied()
            if admin:self.service._admin(actor)
            yield db,actor

    def audit(self,db,actor,organization,action,target):
        self.service.auth.audit(db,actor.id,organization,'training_'+action,target)

    def participant(self,token,organization,name,email,group,approved=False):
        if approved is not True:raise v.invalid('Confirme autorização para cadastrar o participante.')
        name,email,group=v.text(name),v.email(email),v.text(group,64)
        with self.scope(token,organization,'participant_add',True) as (db,actor):
            if db.execute('SELECT count(*) FROM training_people WHERE organization_id=?',(organization,)).fetchone()[0]>=1000:
                raise v.invalid('Limite inicial: 1000 participantes por organização.')
            identifier=str(uuid4())
            db.execute('INSERT INTO training_people VALUES (?,?,?,?,?,1,?)',(identifier,organization,email,name,group,actor.id))
            self.audit(db,actor,organization,'participant_added',identifier)
            return dict(id=identifier,name=name,email=email,group=group,active=True)

    def participants(self,token,organization):
        with self.scope(token,organization,'participants',True) as (db,_):
            return [dict(r) for r in db.execute('SELECT id,name,email,group_name,active FROM training_people WHERE organization_id=? ORDER BY name,id LIMIT 1000',(organization,))]

    def participant_state(self,token,organization,identifier,active):
        if type(active) is not bool:raise v.invalid()
        with self.scope(token,organization,'participant_state',True) as (db,actor):
            if not db.execute('SELECT 1 FROM training_people WHERE id=? AND organization_id=?',(identifier,organization)).fetchone():raise denied()
            db.execute('UPDATE training_people SET active=? WHERE id=?',(int(active),identifier))
            self.audit(db,actor,organization,'participant_state',identifier)
            return dict(id=identifier,active=active)

    def create(self,token,organization,name,group,base_url,kind='document',starts=None,runs=1,interval_days=30,window_days=2,delivery_mode='local'):
        name,group,url=v.text(name),v.text(group,64),v.base_url(base_url)
        if kind not in ('document','response'):raise v.invalid()
        if delivery_mode not in ('local','smtp'):raise v.invalid()
        from .mail import TEMPLATES
        template=json.dumps(TEMPLATES[kind],sort_keys=True)
        runs=v.integer(runs,1,12);interval_days=v.integer(interval_days,7,365);window_days=v.integer(window_days,1,7)
        starts=v.timestamp(self.clock() if starts is None else starts)
        if starts<self.clock()-60 or starts>self.clock()+366*86400:raise v.invalid('Início precisa estar entre agora e um ano.')
        with self.scope(token,organization,'campaign_create',True) as (db,actor):
            count=db.execute('SELECT count(*) FROM training_campaigns WHERE organization_id=?',(organization,)).fetchone()[0]
            if count>=200:raise v.invalid('Limite inicial: 200 campanhas por organização; aplique retenção.')
            identifier=str(uuid4())
            db.execute('''INSERT INTO training_campaigns(id,organization_id,name,kind,group_name,template,delivery_mode,status,created,starts,window_days,interval_days,runs,base_url)
                VALUES (?,?,?,?,?,?,?,'draft',?,?,?,?,?,?)''',(identifier,organization,name,kind,group,template,delivery_mode,self.clock(),starts,window_days,interval_days,runs,url))
            self.audit(db,actor,organization,'campaign_created',identifier)
            return self._preview(db,organization,identifier)

    @staticmethod
    def campaign(db,organization,identifier):
        row=db.execute('SELECT * FROM training_campaigns WHERE id=? AND organization_id=?',(identifier,organization)).fetchone()
        if row is None:raise denied()
        return dict(row)

    def _preview(self,db,organization,identifier):
        campaign=self.campaign(db,organization,identifier)
        roster=[dict(r) for r in db.execute('SELECT id,name,email FROM training_people WHERE organization_id=? AND group_name=? AND active=1 ORDER BY id LIMIT 501',(organization,campaign['group_name']))]
        if campaign['status']!='draft':
            roster=[dict(r) for r in db.execute('SELECT DISTINCT p.id,p.name,p.email FROM training_people p JOIN training_jobs j ON j.person_id=p.id WHERE j.campaign_id=? ORDER BY p.id',(identifier,))]
        if len(roster)>500:raise v.invalid('Campanha limitada a 500 participantes.')
        plan=dict(campaign=campaign,audience=roster,message=json.loads(campaign['template']),exercise_only=True,credential_collection=False)
        plan['approval']=v.digest(plan) if campaign['status']=='draft' else campaign['approval_hash']
        return plan

    def preview(self,token,organization,identifier):
        with self.scope(token,organization,'preview',True) as (db,_):return self._preview(db,organization,identifier)

    def approve(self,token,organization,identifier,approval):
        with self.scope(token,organization,'approve',True) as (db,actor):
            plan=self._preview(db,organization,identifier);campaign=plan['campaign']
            if campaign['status']!='draft' or not isinstance(approval,str) or not secrets.compare_digest(plan['approval'],approval):
                raise v.invalid('Plano alterado ou já aprovado; gere e revise uma nova prévia.')
            if not plan['audience']:raise v.invalid('Nenhum participante ativo no grupo.')
            if len(plan['audience'])>100*campaign['window_days']:raise v.invalid('Público excede 100 envios/dia na janela; amplie a janela ou reduza o grupo.')
            current=db.execute('SELECT count(*) FROM training_jobs j JOIN training_campaigns c ON c.id=j.campaign_id WHERE c.organization_id=?',(organization,)).fetchone()[0]
            if current+len(plan['audience'])*campaign['runs']>10000:raise v.invalid('Limite inicial: 10000 mensagens retidas por organização.')
            for person in plan['audience']:
                for run in range(campaign['runs']):
                    raw=secrets.token_urlsafe(32);due=campaign['starts']+run*campaign['interval_days']*86400
                    db.execute('''INSERT INTO training_jobs(id,campaign_id,person_id,run,due,expires,state,token_hash,token_secret)
                        VALUES (?,?,?,?,?,?,'queued',?,?)''',(str(uuid4()),identifier,person['id'],run+1,due,due+campaign['window_days']*86400,token_hash(raw),raw))
            db.execute("UPDATE training_campaigns SET status='approved',approval_hash=?,approved_by=? WHERE id=?",(approval,actor.id,identifier))
            self.audit(db,actor,organization,'campaign_approved',identifier)
            return dict(id=identifier,status='approved',scheduled_jobs=len(plan['audience'])*campaign['runs'],approval=approval)

    def state(self,token,organization,identifier,state):
        if state not in ('paused','approved','cancelled'):raise v.invalid()
        with self.scope(token,organization,'state',True) as (db,actor):
            current=self.campaign(db,organization,identifier)
            allowed={'approved':('paused','cancelled'),'paused':('approved','cancelled')}
            if state not in allowed.get(current['status'],()):raise v.invalid('Transição de campanha inválida.')
            db.execute('UPDATE training_campaigns SET status=? WHERE id=?',(state,identifier))
            if state=='cancelled':db.execute("UPDATE training_jobs SET state='cancelled',error='campaign_cancelled' WHERE campaign_id=? AND state IN ('queued','failed')",(identifier,))
            self.audit(db,actor,organization,'campaign_'+state,identifier)
            return dict(id=identifier,status=state,warning='Mensagens já aceitas ou em resultado incerto não podem ser recolhidas.')

    def acknowledge(self,token,organization,identifier):
        with self.scope(token,organization,'acknowledge') as (db,actor):
            if actor.role not in ('platform_admin','admin','operator'):raise denied()
            row=db.execute('''SELECT j.id FROM training_jobs j JOIN training_campaigns c ON c.id=j.campaign_id
                JOIN training_events e ON e.job_id=j.id AND e.kind='reported' WHERE j.id=? AND c.organization_id=?''',(identifier,organization)).fetchone()
            if row is None:raise denied()
            db.execute("INSERT OR IGNORE INTO training_events VALUES (?,'acknowledged',?)",(identifier,self.clock()))
            self.audit(db,actor,organization,'report_acknowledged',identifier)
            return dict(id=identifier,status='acknowledged',production_incident=False)
