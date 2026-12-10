"""Training commands reuse the SaaS login and scoped authorization."""
from pathlib import Path
from .service import Training
from . import reports,privacy

COMMANDS=('training-person-add','training-person-state','training-people','training-create','training-preview','training-approve',
          'training-state','training-list','training-report','training-compare','training-acknowledge','training-forget','training-purge','training-restore-check','training-worker','training-smtp-config-check','training-serve')


def register(commands):
    for name in COMMANDS:
        sub=commands.add_parser(name)
        if name not in ('training-worker','training-restore-check','training-smtp-config-check'):sub.add_argument('--organization',required=True)
        if name=='training-person-add':
            sub.add_argument('--name',required=True);sub.add_argument('--email',required=True);sub.add_argument('--group',required=True);sub.add_argument('--authorized',action='store_true')
        if name in ('training-person-state','training-forget'):sub.add_argument('--person',required=True)
        if name=='training-person-state':sub.add_argument('--status',choices=('active','disabled'),required=True)
        if name=='training-create':
            sub.add_argument('--name',required=True);sub.add_argument('--group',required=True);sub.add_argument('--base-url',required=True)
            sub.add_argument('--kind',choices=('document','response'),default='document');sub.add_argument('--starts',type=float)
            sub.add_argument('--runs',type=int,default=1);sub.add_argument('--interval-days',type=int,default=30);sub.add_argument('--window-days',type=int,default=2)
            sub.add_argument('--delivery-mode',choices=('local','smtp'),default='local')
        if name in ('training-preview','training-approve','training-state','training-report','training-compare'):sub.add_argument('--campaign',required=True)
        if name=='training-compare':sub.add_argument('--baseline',required=True);sub.add_argument('--export-dir',type=Path)
        if name=='training-acknowledge':sub.add_argument('--job',required=True)
        if name=='training-approve':sub.add_argument('--approve',required=True)
        if name=='training-state':sub.add_argument('--status',choices=('paused','approved','cancelled'),required=True)
        if name=='training-report':sub.add_argument('--individual',action='store_true');sub.add_argument('--export-dir',type=Path)
        if name in ('training-forget','training-purge'):sub.add_argument('--confirm',action='store_true')
        if name=='training-worker':sub.add_argument('--limit',type=int,default=20);sub.add_argument('--smtp-config',type=Path)
        if name=='training-smtp-config-check':sub.add_argument('--smtp-config',type=Path,required=True)
        if name=='training-serve':sub.add_argument('--port',type=int,default=8777);sub.add_argument('--public-origin')


def execute(service,token,args):
    training=Training(service);name=args.command
    if name=='training-worker':
        from .mail import SMTPMail
        from .worker import run
        return run(training,SMTPMail(args.smtp_config) if args.smtp_config else None,args.limit)
    if name=='training-restore-check':return privacy.restore_check(training,token)
    if name=='training-smtp-config-check':
        from .mail import SMTPMail
        with service._operation(token,'training_smtp_config_check') as (db,actor):
            service._platform(actor);adapter=SMTPMail(args.smtp_config)
            service.auth.audit(db,actor.id,None,'training_smtp_config_checked','private_configuration')
            return dict(status='configuration_declared_not_verified',approved_recipient_count=len(adapter.allowed),tls_required=True,dns_verified=False,delivery_verified=False,public_endpoint_verified=False,network_attempted=False)
    org=args.organization
    if name=='training-person-add':return training.participant(token,org,args.name,args.email,args.group,args.authorized)
    if name=='training-person-state':return training.participant_state(token,org,args.person,args.status=='active')
    if name=='training-people':return dict(items=training.participants(token,org))
    if name=='training-create':return training.create(token,org,args.name,args.group,args.base_url,args.kind,args.starts,args.runs,args.interval_days,args.window_days,args.delivery_mode)
    if name=='training-preview':return training.preview(token,org,args.campaign)
    if name=='training-approve':return training.approve(token,org,args.campaign,args.approve)
    if name=='training-state':return training.state(token,org,args.campaign,args.status)
    if name=='training-list':return dict(items=reports.listing(training,token,org))
    if name=='training-report':
        document=reports.report(training,token,org,args.campaign,args.individual)
        return dict(document=document,export=reports.export(document,args.export_dir)) if args.export_dir else document
    if name=='training-compare':
        from .comparison import compare
        document=compare(training,token,org,args.baseline,args.campaign)
        return dict(document=document,export=reports.export(document,args.export_dir)) if args.export_dir else document
    if name=='training-forget':return privacy.forget(training,token,org,args.person,args.confirm)
    if name=='training-purge':return privacy.purge(training,token,org,args.confirm)
    if name=='training-acknowledge':return training.acknowledge(token,org,args.job)
    if name=='training-serve':
        # A valid scoped session is required to launch; HTTP logins use the existing tenant credentials.
        with training.scope(token,org,'serve',True):pass
        from .web import create_server
        server=create_server(training,org,args.port,args.public_origin)
        print('Treinamento local: http://127.0.0.1:'+str(server.server_port)+' — mantenha este terminal aberto.',flush=True)
        try:server.serve_forever(poll_interval=.2)
        finally:server.server_close()
        return dict(stopped=True)
    raise ValueError('Unknown training command')
