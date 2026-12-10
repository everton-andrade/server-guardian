"""Opt-in workspace guard over the existing plan/broker; not a new authority."""
from datetime import datetime,timedelta,timezone
import hashlib
import os
from pathlib import Path
from .policy import digest,validate,window_open
from .resolver import allowed
from .storage import read,write,directory
from .exceptions import timestamp

POLICY='standards-policy.json'
BINDING='standards-binding.json'


def now_utc():return datetime.now(timezone.utc)


def attach(root,policy):
    root=directory(root)
    if not (root/'group.json').is_file():raise ValueError('Inicialize primeiro o workspace existente com guardian-ops')
    policy=validate(policy)
    # Invalid/expired exceptions must be reviewed before attaching.
    from .resolver import preview
    preview(policy)
    write(root/POLICY,policy)
    return dict(status='policy_attached',policy_hash=digest(policy),workspace=str(root),external_transmission=False)


def before_plan(root,control,now=None):
    root=Path(root)
    if not os.path.lexists(root/POLICY):return None
    directory(root)
    return allowed(validate(read(root/POLICY)),control,now or now_utc())


def bind(root,control,now=None):
    root=Path(root);now=now or now_utc();review=before_plan(root,control,now)
    if review is None:return None
    raw=(root/'plan.json').read_bytes();plan=read(root/'plan.json')
    from companies.platform import controls
    declaration=controls().lookup(control).declaration
    if plan['control']!=declaration:raise ValueError('Plano não corresponde ao controle revisado')
    binding=dict(schema='sg.standards.binding.v1',policy_hash=digest(review['policy']),review_hash=review['review_hash'],control=control,plan_hash=plan['plan_hash'],plan_file_hash=hashlib.sha256(raw).hexdigest(),created_at=now.isoformat(),expires_at=(now+timedelta(minutes=15)).isoformat())
    binding['approval_hash']=digest(binding)
    write(root/BINDING,binding)
    return binding


def guard_apply(root,approval,policy_approval,now=None):
    root=Path(root)
    if not os.path.lexists(root/POLICY):return
    now=now or now_utc();directory(root);binding=read(root/BINDING)
    unsigned={k:v for k,v in binding.items() if k!='approval_hash'}
    if not policy_approval or binding['approval_hash']!=policy_approval or digest(unsigned)!=policy_approval:raise ValueError('Aceite deve corresponder à revisão de política e plano')
    created,expiry=timestamp(binding['created_at']),timestamp(binding['expires_at'])
    if not created<=now<expiry or expiry-created>timedelta(minutes=15):raise ValueError('Revisão vencida; crie novo workspace e plano')
    review=before_plan(root,binding['control'],now)
    if digest(review['policy'])!=binding['policy_hash'] or review['review_hash']!=binding['review_hash']:raise ValueError('Política ou catálogo mudou; revise novamente')
    if not window_open(review['policy']['maintenance_window'],now):raise ValueError('Fora da janela de manutenção')
    raw=(root/'plan.json').read_bytes();plan=read(root/'plan.json')
    if hashlib.sha256(raw).hexdigest()!=binding['plan_file_hash'] or plan['plan_hash']!=binding['plan_hash'] or approval!=binding['plan_hash']:raise ValueError('Plano mudou após a revisão')


def workflow(root):
    # Same import/bootstrap used by guardian-ops; no alternate execution engine.
    import sys
    project=Path(__file__).resolve().parents[4]
    for name in ('tools','sg-module00-controller-agent-v0.1'):
        value=str(project/name)
        if value not in sys.path:sys.path.insert(0,value)
    from operator_flow import Workflow
    return Workflow(Path(root))


def plan(root,control):
    if not os.path.lexists(Path(root)/POLICY):raise ValueError('Vincule a política primeiro')
    backend=workflow(root).plan(control)
    return dict(status='planned_not_applied',plan_hash=backend['plan_hash'],binding=read(Path(root)/BINDING),external_transmission=False)


def apply(root,approval):
    binding=read(Path(root)/BINDING)
    return workflow(root).apply(binding['plan_hash'],policy_approval=approval)
