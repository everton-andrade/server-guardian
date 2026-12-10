"""Tenant-scoped machines, verified observations and read-only monitoring schedules."""
import json
import secrets
from uuid import uuid4

from .authentication import token_hash
from .models import SaaSError,denied,organization_name,username
from . import remote_adapter as remote


class Machines:
    def __init__(self,service,collector=None):
        self.service=service
        self.collector=collector or remote.collect

    def scope(self,db,actor,organization,write=False,admin=False):
        org=self.service._organization(db,actor,organization)
        if admin:self.service._admin(actor)
        elif write and actor.role not in ('platform_admin','admin','operator'):raise denied()
        if write and not org['active']:raise denied()
        return org

    def row(self,db,actor,organization,machine,write=False):
        self.scope(db,actor,organization,write)
        if not isinstance(machine,str):raise denied()
        row=db.execute('SELECT * FROM machines WHERE id=? AND organization_id=?',(machine,organization)).fetchone()
        if row is None:raise denied()
        return dict(row)

    def invite(self,token,organization,name,connection,ttl=900):
        name=organization_name(name)
        if type(ttl) is not int or not 60<=ttl<=3600:raise SaaSError('invalid_input','Convite deve durar de 60 a 3600 segundos.')
        with self.service._operation(token,'machine_invite') as (db,actor):
            self.scope(db,actor,organization,True,True)
            config=remote.normalize(connection)
            raw=secrets.token_urlsafe(32)
            db.execute('DELETE FROM machine_invites WHERE expires<=? OR used=1',(self.service.auth.clock(),))
            db.execute('INSERT INTO machine_invites VALUES (?,?,?,?,?,0)',(token_hash(raw),organization,name,remote.encode(config),self.service.auth.clock()+ttl))
            self.service.auth.audit(db,actor.id,organization,'machine_invite_created',config['agent_id'])
            return dict(invite=raw,expires_in_seconds=ttl,organization_id=organization)

    def enroll(self,token,invite,group='default'):
        group=username(group)
        # No remote action occurs before authenticated organization/admin validation.
        with self.service._operation(token,'machine_enroll') as (db,actor):
            row=db.execute('SELECT * FROM machine_invites WHERE hash=? AND used=0 AND expires>?',(token_hash(invite),self.service.auth.clock())).fetchone()
            if row is None:raise denied()
            self.scope(db,actor,row['organization_id'],True,True)
            invitation=dict(row)
        reply=self.collector(json.loads(invitation['connection']))
        with self.service._operation(token,'machine_enroll_commit') as (db,actor):
            self.scope(db,actor,invitation['organization_id'],True,True)
            live=db.execute('SELECT * FROM machine_invites WHERE hash=? AND used=0 AND expires>?',(token_hash(invite),self.service.auth.clock())).fetchone()
            if live is None:raise denied()
            config=json.loads(live['connection']);self.validate_reply(config,reply)
            identifier=str(uuid4());now=self.service.auth.clock()
            inventory=reply['result']['inventory']
            db.execute('INSERT INTO machines VALUES (?,?,?,?,?,?,?,?,?,?,?)',(identifier,live['organization_id'],config['agent_id'],live['name'],group,live['connection'],now,remote.encode(inventory),now,now,None))
            self.record(db,identifier,reply,{},now)
            db.execute('UPDATE machine_invites SET used=1 WHERE hash=?',(token_hash(invite),))
            self.service.auth.audit(db,actor.id,live['organization_id'],'machine_enrolled',identifier)
            return dict(id=identifier,name=live['name'],group=group,status='current')

    @staticmethod
    def validate_reply(config,reply):
        if not isinstance(reply,dict) or reply.get('status')!='success' or reply.get('server_id')!=config['agent_id']:
            raise SaaSError('invalid_observation','Resposta não corresponde à máquina cadastrada.')
        if not isinstance(reply.get('request_id'),str) or not isinstance(reply.get('result',{}).get('inventory'),dict):
            raise SaaSError('invalid_observation','Inventário ausente ou inválido.')
        if len(remote.encode(reply).encode())>100_000:raise SaaSError('invalid_observation','Resposta acima do limite.')

    @staticmethod
    def drift(baseline,current):
        # Ignore unrelated per-request timestamps. Missing coverage stays visible.
        fields=('distribution','version','kernel','fleet','security_configuration')
        changes={key:dict(before=baseline.get(key),after=current.get(key)) for key in fields if baseline.get(key)!=current.get(key)}
        from .access_review import mapping
        for name,section,field in (('effective_ssh','access_diagnostics','ssh'),('accounts_privileges','access_diagnostics','accounts'),('critical_files','integrity_diagnostics','files')):
            before=mapping(baseline.get(section)).get(field);after=mapping(current.get(section)).get(field)
            if name=='effective_ssh':before=mapping(before).get('values');after=mapping(after).get('values')
            if before!=after:changes[name]=dict(before=before,after=after)
        return changes

    @staticmethod
    def record(db,machine,reply,drift,now):
        return db.execute('INSERT INTO machine_observations(machine_id,request_id,at,inventory,response,drift) VALUES (?,?,?,?,?,?)',
                   (machine,reply['request_id'],now,remote.encode(reply['result']['inventory']),remote.encode(reply),remote.encode(drift))).lastrowid

    def collect(self,token,organization,machine):
        with self.service._operation(token,'machine_collect') as (db,actor):
            row=self.row(db,actor,organization,machine,True)
        try:
            config=json.loads(row['connection']);reply=self.collector(config);self.validate_reply(config,reply)
        except Exception as exc:
            with self.service._operation(token,'machine_collect_failure') as (db,actor):
                self.row(db,actor,organization,machine,True)
                db.execute('UPDATE machines SET last_attempt=?,last_error=? WHERE id=?',(self.service.auth.clock(),type(exc).__name__,machine))
            return dict(id=machine,status='unavailable',error='collection_failed')
        with self.service._operation(token,'machine_collect_commit') as (db,actor):
            row=self.row(db,actor,organization,machine,True);now=self.service.auth.clock()
            drift=self.drift(json.loads(row['baseline']),reply['result']['inventory'])
            observation_id = self.record(db,machine,reply,drift,now)
            db.execute('UPDATE machines SET last_verified=?,last_attempt=?,last_error=NULL WHERE id=?',(now,now,machine))
            return dict(id=machine,status='attention' if drift else 'current',changes=list(drift),observation_id=observation_id)

    def accept_baseline(self,token,organization,machine,observation):
        if type(observation) is not int or observation<1:raise SaaSError('invalid_input','Use o ID inteiro positivo da observação revisada.')
        with self.service._operation(token,'machine_baseline') as (db,actor):
            self.scope(db,actor,organization,True,True);self.row(db,actor,organization,machine)
            latest=db.execute('SELECT id,inventory FROM machine_observations WHERE machine_id=? ORDER BY id DESC LIMIT 1',(machine,)).fetchone()
            if latest is None or latest['id']!=observation:raise SaaSError('stale_approval','Revise e aprove o ID da observação mais recente.')
            db.execute('UPDATE machines SET baseline=? WHERE id=?',(latest['inventory'],machine))
            self.service.auth.audit(db,actor.id,organization,'machine_baseline_accepted',machine)
            return dict(id=machine,baseline_observation=observation)

    def list(self,token,organization,group=None):
        if group is not None:group=username(group)
        with self.service._operation(token,'machines_list') as (db,actor):
            self.scope(db,actor,organization)
            query='SELECT * FROM machines WHERE organization_id=?';args=[organization]
            if group is not None:query+=' AND group_name=?';args.append(group)
            rows=db.execute(query+' ORDER BY name LIMIT 1001',args).fetchall()
            if len(rows)>1000:raise SaaSError('scope_too_large','Use grupos com no máximo 1000 máquinas por consulta.')
            return [self.public(db,dict(row)) for row in rows]

    def public(self,db,row):
        latest=db.execute('SELECT id,inventory,at FROM machine_observations WHERE machine_id=? ORDER BY id DESC LIMIT 1',(row['id'],)).fetchone()
        now=self.service.auth.clock();inventory=json.loads(latest['inventory']) if latest else {}
        drift=self.drift(json.loads(row['baseline']),inventory) if latest else {}
        age=now-row['last_verified'] if row['last_verified'] is not None else None
        status='unavailable' if row['last_error'] else 'stale' if age is None or age>3600 else 'attention' if drift else 'current'
        maintenance=inventory.get('maintenance',dict(status='unavailable',reason='Agent sem observador de manutenção'))
        if not isinstance(maintenance,dict):maintenance=dict(status='unavailable')
        issues=[]
        if status!='current':issues.append(status)
        if maintenance.get('status')!='available':issues.append('maintenance_unknown')
        if maintenance.get('catalog_status')!='current':issues.append('update_catalog_unknown_or_stale')
        if maintenance.get('updates',0):issues.append('updates_pending')
        if maintenance.get('reboot_required') is True:issues.append('reboot_pending')
        if maintenance.get('reboot_required') is None:issues.append('reboot_unknown')
        security_section=inventory.get('security_configuration',{})
        security=security_section.get('values',{}) if isinstance(security_section,dict) else {}
        if not isinstance(security,dict):security={}
        if not security or any(v is None for v in security.values()):issues.append('security_configuration_unknown')
        from .diagnostic_policy import summary as diagnostic_summary
        diagnostics=diagnostic_summary(db,row,inventory)
        issues.extend(diagnostics['updates']['issues'])
        issues.extend(diagnostics['access']['issues'])
        issues.extend(diagnostics['integrity']['issues'])
        if diagnostics['listeners']['status']!='within_policy':issues.append('listener_'+diagnostics['listeners']['status'])
        if issues and status=='current':status='attention'
        return dict(id=row['id'],name=row['name'],group=row['group_name'],agent_id=row['agent_id'],status=status,last_verified=row['last_verified'],
                    last_attempt=row['last_attempt'],observation_id=latest['id'] if latest else None,changes=drift,maintenance=maintenance,issues=issues,diagnostics=diagnostics)

    def history(self,token,organization,machine):
        with self.service._operation(token,'machine_history') as (db,actor):
            self.row(db,actor,organization,machine)
            rows=db.execute('SELECT id,at,request_id,inventory,drift FROM machine_observations WHERE machine_id=? ORDER BY id DESC LIMIT 100',(machine,)).fetchall()
            return [dict(id=r['id'],at=r['at'],request_id=r['request_id'],inventory=json.loads(r['inventory']),changes=json.loads(r['drift'])) for r in rows]

    def collect_group(self,token,organization,group=None):
        with self.service._operation(token,'monitor_authorize') as (db,actor):self.scope(db,actor,organization,True)
        return [self.collect(token,organization,m['id']) for m in self.list(token,organization,group)]

    def schedule(self,token,organization,interval):
        if type(interval) is not int or not 60<=interval<=86400:raise SaaSError('invalid_input','Intervalo deve ser de 60 a 86400 segundos.')
        with self.service._operation(token,'monitor_schedule') as (db,actor):
            self.scope(db,actor,organization,True,True)
            db.execute('INSERT INTO machine_schedules VALUES (?,?,NULL) ON CONFLICT(organization_id) DO UPDATE SET interval_seconds=excluded.interval_seconds',(organization,interval))
            self.service.auth.audit(db,actor.id,organization,'monitor_scheduled',str(interval))
        return dict(interval_seconds=interval,scope='read_only')

    def tick(self,token,organization):
        with self.service._operation(token,'monitor_tick') as (db,actor):
            self.scope(db,actor,organization,True)
            row=db.execute('SELECT * FROM machine_schedules WHERE organization_id=?',(organization,)).fetchone()
            if row is None:raise SaaSError('schedule_required','Configure monitor-schedule antes de monitor-tick.')
            now=self.service.auth.clock()
            if row['last_started'] is not None and now<row['last_started']+row['interval_seconds']:return dict(status='not_due',items=[])
            db.execute('UPDATE machine_schedules SET last_started=? WHERE organization_id=?',(now,organization))
        return dict(status='collected',items=self.collect_group(token,organization))
