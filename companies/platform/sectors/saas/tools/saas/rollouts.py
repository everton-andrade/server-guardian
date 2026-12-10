"""Organization-scoped, durable bridge to existing plans and guided recovery."""
from contextlib import contextmanager
import fcntl
import json
import os
from uuid import uuid4

from .models import SaaSError,denied
from .remote_adapter import WorkflowAdapter,encode,check_pins
from .storage import private_file


class Rollouts:
    def __init__(self,machines,engine=None):
        self.machines=machines;self.service=machines.service;self.engine=engine or WorkflowAdapter()
        self.root=self.service.store.directory/'operations'
        self.root.mkdir(mode=0o700,exist_ok=True)
        if self.root.is_symlink() or self.root.stat().st_mode & 0o077:raise SaaSError('unsafe_state','Use diretório de operações privado, sem links.')

    @contextmanager
    def lock(self,organization):
        # Organization was authorized before constructing this path; IDs are server-created UUIDs.
        path=self.root/(organization+'.lock')
        fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_NOFOLLOW,0o600)
        try:
            private_file(path)
            try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:raise SaaSError('operation_busy','Outra operação está em andamento neste cliente.') from None
            yield
        finally:os.close(fd)

    def row(self,db,actor,organization,operation,write=False):
        self.machines.scope(db,actor,organization,write)
        row=db.execute('SELECT * FROM machine_operations WHERE id=? AND organization_id=?',(operation,organization)).fetchone()
        if row is None:raise denied()
        return dict(row)

    @staticmethod
    def public(row):
        return dict(id=row['id'],control=row['control'],machines=json.loads(row['machines']),status=row['status'],created=row['created'],updated=row['updated'],approval=row['approval'],result=json.loads(row['result']),
                    guidance='Pendente de reboot não é conclusão. Reinicie por acesso administrativo e use operation-verify. Para restaurar, use operation-recover --confirm. Preserve console, backups e journals.')

    def show(self,token,organization,operation):
        with self.service._operation(token,'operation_read') as (db,actor):return self.public(self.row(db,actor,organization,operation))

    def _finish(self,identifier,status,result,approval=None):
        with self.service.store.transaction() as db:
            db.execute('UPDATE machine_operations SET status=?,updated=?,result=?,approval=COALESCE(?,approval) WHERE id=?',(status,self.service.auth.clock(),encode(result),approval,identifier))

    def plan(self,token,organization,control,identifiers):
        if not isinstance(identifiers,list) or not 1<=len(identifiers)<=32 or len(set(identifiers))!=len(identifiers):
            raise SaaSError('invalid_input','Selecione de 1 a 32 máquinas distintas; comece por uma piloto.')
        with self.service._operation(token,'operation_plan_authorize') as (db,actor):self.machines.scope(db,actor,organization,True)
        with self.lock(organization):
            with self.service._operation(token,'operation_plan') as (db,actor):
                selected=[self.machines.row(db,actor,organization,i,True) for i in identifiers]
                for active in db.execute("SELECT machines FROM machine_operations WHERE organization_id=? AND control=? AND status NOT IN ('completed','restored','cancelled')",(organization,control)):
                    if set(identifiers).intersection(json.loads(active['machines'])):
                        raise SaaSError('reconciliation_required','Já existe plano ou operação pendente para este controle e máquina. Verifique, recupere ou cancele um plano ainda não aplicado.')
                identifier=str(uuid4());now=self.service.auth.clock()
                db.execute("INSERT INTO machine_operations(id,organization_id,control,machines,status,created,updated) VALUES (?,?,?,?,'planning',?,?)",(identifier,organization,control,encode(identifiers),now,now))
                self.service.auth.audit(db,actor.id,organization,'operation_planning',identifier)
            try:
                plan=self.engine.plan(self.root/identifier,selected,control)
                self._finish(identifier,'ready',dict(plan=plan),plan['plan_hash'])
            except Exception as exc:
                self._finish(identifier,'needs_review',dict(error=type(exc).__name__))
                raise SaaSError('planning_failed','Planejamento interrompido; confira pins, broker, saúde e evidências. Nenhuma aplicação foi solicitada.') from None
        return self.show(token,organization,identifier)

    def action(self,token,organization,operation,action,approval=None,confirm=False):
        if action not in ('apply','verify','recover'):raise SaaSError('invalid_input','Ação inválida.')
        with self.service._operation(token,'operation_authorize') as (db,actor):self.row(db,actor,organization,operation,True)
        with self.lock(organization):
            with self.service._operation(token,'operation_'+action) as (db,actor):
                row=self.row(db,actor,organization,operation,True)
                if row['status']=='cancelled':raise SaaSError('operation_cancelled','Plano cancelado não pode executar operações.')
                if action=='apply':
                    if row['status'] not in ('ready','pending_reboot'):raise SaaSError('reconciliation_required','Não repita uma aplicação incerta. Use operation-verify e revise o estado.')
                    if not approval or approval!=row['approval']:raise SaaSError('approval_required','Aprovação deve corresponder ao hash do plano atual.')
                if action=='recover' and not confirm:raise SaaSError('confirmation_required','Recuperação exige --confirm.')
                if row['status']=='planning' or not row['approval']:raise SaaSError('plan_required','Planejamento ainda não foi concluído.')
                for i in json.loads(row['machines']):
                    machine=self.machines.row(db,actor,organization,i,True);check_pins(json.loads(machine['connection']))
                # Persist intention before dispatch. Crash/timeout never silently retries apply.
                db.execute('UPDATE machine_operations SET status=?,updated=? WHERE id=?',('dispatching_'+action,self.service.auth.clock(),operation))
                self.service.auth.audit(db,actor.id,organization,'operation_'+action+'_started',operation)
            try:
                result=self.engine.action(self.root/operation,action,approval)
                self._finish(operation,result['status'],result)
            except Exception as exc:
                self._finish(operation,'needs_review',dict(error=type(exc).__name__,instruction='Preserve operation workspace and reconcile before another apply'))
                raise SaaSError('operation_uncertain','Operação interrompida ou incerta. Não force nova aplicação; verifique e preserve a recuperação.') from None
            with self.service.store.transaction() as db:
                self.service.auth.audit(db,actor.id,organization,'operation_'+action+'_recorded',operation)
        return self.show(token,organization,operation)


    def cancel(self,token,organization,operation,confirm=False):
        if not confirm:raise SaaSError('confirmation_required','Cancelamento exige --confirm e não restaura alterações já aplicadas.')
        with self.service._operation(token,'operation_cancel_authorize') as (db,actor):self.row(db,actor,organization,operation,True)
        with self.lock(organization):
            with self.service._operation(token,'operation_cancel') as (db,actor):
                row=self.row(db,actor,organization,operation,True)
                if not (row['status']=='ready' or (row['status']=='needs_review' and not row['approval'])):
                    raise SaaSError('reconciliation_required','Só é possível cancelar um plano não aplicado. Para alterações, use verificar/recuperar.')
                db.execute("UPDATE machine_operations SET status='cancelled',updated=? WHERE id=?",(self.service.auth.clock(),operation))
                self.service.auth.audit(db,actor.id,organization,'operation_cancelled',operation)
        return self.show(token,organization,operation)
