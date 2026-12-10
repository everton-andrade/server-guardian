"""Operations CLI registration and dispatch; secrets stay in private files."""
import json
from pathlib import Path
from .models import SaaSError
from .machines import Machines
from .rollouts import Rollouts
from .reports import Reports,export

COMMANDS=('controller-restore-check','machine-access-check','machine-policy','machine-invite','machine-enroll','machine-list','machine-collect','baseline-accept','machine-history',
          'monitor-schedule','monitor-tick','dashboard','monthly-report','operation-plan','operation-apply','operation-verify','operation-recover','operation-show','operation-cancel')


def register(commands):
    for name in COMMANDS:
        sub=commands.add_parser(name)
        if name not in ('machine-enroll','controller-restore-check'):sub.add_argument('--organization',required=True)
        if name=='machine-access-check':sub.add_argument('--machine',required=True)
        if name=='machine-policy':sub.add_argument('--machine',required=True);sub.add_argument('--file',type=Path)
        if name=='machine-invite':
            sub.add_argument('--name',required=True);sub.add_argument('--connection',type=Path,required=True)
            sub.add_argument('--invite-file',type=Path,required=True);sub.add_argument('--ttl',type=int,default=900)
        if name=='machine-enroll':sub.add_argument('--invite-file',type=Path,required=True);sub.add_argument('--group',default='default')
        if name in ('machine-list','machine-collect','dashboard'):sub.add_argument('--group')
        if name in ('baseline-accept','machine-history'):sub.add_argument('--machine',required=True)
        if name=='baseline-accept':sub.add_argument('--observation',type=int,required=True)
        if name=='monitor-schedule':sub.add_argument('--interval',type=int,default=900)
        if name in ('dashboard','monthly-report'):sub.add_argument('--export-dir',type=Path)
        if name=='monthly-report':sub.add_argument('--month',required=True)
        if name=='operation-plan':
            sub.add_argument('--control',required=True)
            selection=sub.add_mutually_exclusive_group(required=True)
            selection.add_argument('--machine',action='append');selection.add_argument('--group')
        if name.startswith('operation-') and name!='operation-plan':sub.add_argument('--operation',required=True)
        if name=='operation-apply':sub.add_argument('--approve',required=True)
        if name in ('operation-recover','operation-cancel'):sub.add_argument('--confirm',action='store_true')
    sub=commands.add_parser('monitor-worker',help='Worker local da conta proprietária; executa apenas coletas agendadas, sem sessão.')
    sub.add_argument('--limit',type=int,default=32)


def execute(service,token,args):
    from .cli import save_session,read_session
    machines=Machines(service);name=args.command
    if name=='monitor-worker':
        from .monitor import tick
        return tick(machines,args.limit)
    if name=='controller-restore-check':
        from .recovery_check import restore_check
        return restore_check(service,token)
    if name=='machine-access-check':
        from .access_checks import AccessChecks
        return AccessChecks(machines).run(token,args.organization,args.machine)
    if name=='machine-policy':
        from .diagnostic_policy import Policies
        policies=Policies(machines)
        if args.file:
            if args.file.stat().st_size>16000:raise SaaSError('invalid_input','Política acima de 16 KB.')
            return policies.set(token,args.organization,args.machine,json.loads(args.file.read_text()))
        return policies.get(token,args.organization,args.machine)
    if name=='machine-invite':
        if args.connection.stat().st_size>64_000:raise SaaSError('invalid_input','Configuração acima do limite.')
        try:connection=json.loads(args.connection.read_text())
        except (ValueError,UnicodeError):raise SaaSError('invalid_input','Configuração de conexão inválida.') from None
        result=machines.invite(token,args.organization,args.name,connection,args.ttl)
        save_session(args.invite_file.absolute(),result.pop('invite'))
        return dict(**result,invite_file=str(args.invite_file.absolute()),next='Execute machine-enroll --invite-file ARQUIVO --group GRUPO na conta do Controller autenticada como administrador do cliente.')
    if name=='machine-enroll':return machines.enroll(token,read_session(args.invite_file.absolute()),args.group)
    if name=='machine-list':return dict(items=machines.list(token,args.organization,args.group))
    if name=='machine-collect':return dict(items=machines.collect_group(token,args.organization,args.group))
    if name=='baseline-accept':return machines.accept_baseline(token,args.organization,args.machine,args.observation)
    if name=='machine-history':return dict(items=machines.history(token,args.organization,args.machine))
    if name=='monitor-schedule':return machines.schedule(token,args.organization,args.interval)
    if name=='monitor-tick':return machines.tick(token,args.organization)
    if name in ('dashboard','monthly-report'):
        reports=Reports(machines)
        document=reports.dashboard(token,args.organization,args.group) if name=='dashboard' else reports.monthly(token,args.organization,args.month)
        return dict(document=document,export=export(document,args.export_dir)) if args.export_dir else document
    operations=Rollouts(machines)
    if name=='operation-plan':
        identifiers=args.machine if args.machine is not None else [m['id'] for m in machines.list(token,args.organization,args.group)]
        return operations.plan(token,args.organization,args.control,identifiers)
    if name=='operation-show':return operations.show(token,args.organization,args.operation)
    if name=='operation-cancel':return operations.cancel(token,args.organization,args.operation,args.confirm)
    return operations.action(token,args.organization,args.operation,name.removeprefix('operation-'),getattr(args,'approve',None),getattr(args,'confirm',False))


def present(result,command):
    from .reports import LABELS
    if command=='controller-restore-check':
        print('Estado local restaurado e comparado em cópia isolada. O original não foi sobrescrito.')
        print(result['scope']);return True
    if command=='machine-access-check':
        print(result['guidance']);return True
    if command in ('dashboard','monthly-report'):
        document=result.get('document',result);view=document.get('current',document)
        print('Saúde das máquinas — '+document['organization_id'])
        for m in view['machines']:
            print(m['name']+': '+LABELS.get(m['status'],m['status'])+' | grupo '+m['group'])
            for issue in m['issues']:print('  • '+LABELS.get(issue,issue))
            from .diagnostic_view import describe
            for line in describe(m):print('  '+line)
        if not view['machines']:print('Nenhuma máquina cadastrada.')
        print('Operações pendentes: '+str(len(view.get('pending_operations',[]))))
        print(view['guidance'])
        if 'export' in result:print('Abra o relatório: '+result['export']['html'])
        return True
    if command.startswith('operation-'):
        from tools.fleet_report import BATCH_LABEL
        print('Operação '+result['id']+': '+BATCH_LABEL.get(result['status'],result['status']))
        print('Controle: '+result['control']+' | máquinas: '+str(len(result['machines'])))
        if result['status']=='ready':print('Revise o plano em --json. Hash para aprovação: '+str(result['approval']))
        print(result['guidance'])
        return True
    return False
