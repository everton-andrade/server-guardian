"""Local SaaS CLI with scoped fleet operations delegated to the existing broker."""
import argparse
import getpass
import json
import os
import re
import sqlite3
import sys
from pathlib import Path

from .models import ROLES, SaaSError, authentication_failed
from .service import SaaS
from .storage import outside_code, private_file


class Parser(argparse.ArgumentParser):
    def error(self, message):
        # Never echo arbitrary command-line values: a mistaken password argument must not leak.
        if '--json' in sys.argv:
            print(json.dumps(dict(schema='sg.saas.cli.v1', ok=False, error=dict(code='invalid_arguments', message='Argumentos inválidos; consulte --help.'))))
        else:
            self.print_usage(sys.stderr)
            print('Argumentos inválidos; consulte --help. Senhas não são aceitas na linha de comando.', file=sys.stderr)
        raise SystemExit(2)


def parser():
    p = Parser(description='Administração local do SaaS e treinamento autorizado.')
    p.add_argument('--state', type=Path, required=True, help='Diretório privado de estado (0700).')
    p.add_argument('--session-file', type=Path, help='Arquivo privado da sessão; padrão: STATE/session.token.')
    p.add_argument('--json', action='store_true', help='Saída JSON para automação.')
    commands = p.add_subparsers(dest='command', required=True)
    for name in ('init', 'login', 'recover-platform'):
        sub = commands.add_parser(name)
        sub.add_argument('--name', required=True, help='Nome de usuário.')
        sub.add_argument('--password-stdin', action='store_true', help='Ler senha de stdin, sem exibi-la.')
        if name == 'login':
            sub.add_argument('--organization', help='ID da organização; omitir apenas para a plataforma.')
        if name == 'recover-platform':
            sub.add_argument('--confirm', action='store_true', help='Confirmar recuperação administrativa local.')
    for name in ('whoami', 'logout'):
        commands.add_parser(name)
    sub = commands.add_parser('org-create');sub.add_argument('--name', required=True)
    sub = commands.add_parser('org-list');sub.add_argument('--after', default='')
    sub = commands.add_parser('org-show');sub.add_argument('--organization', required=True)
    sub = commands.add_parser('org-state');sub.add_argument('--organization', required=True);sub.add_argument('--status', choices=('active','suspended'), required=True)
    for name in ('user-add','user-list','user-state','user-role','user-reset-password'):
        sub = commands.add_parser(name);sub.add_argument('--organization', required=True)
        if name == 'user-add':
            sub.add_argument('--name', required=True)
        elif name != 'user-list':
            sub.add_argument('--user', required=True, help='ID do usuário, não o nome.')
        if name in ('user-add','user-role'):
            sub.add_argument('--role', choices=ROLES, required=True)
        if name in ('user-add','user-reset-password'):
            sub.add_argument('--password-stdin', action='store_true')
        if name == 'user-list':
            sub.add_argument('--after', default='')
        if name == 'user-state':
            sub.add_argument('--status', choices=('active','disabled'), required=True)
    sub = commands.add_parser('audit');sub.add_argument('--organization');sub.add_argument('--after', type=int, default=0)
    from .cli_operations import register
    register(commands)
    from .training.cli import register as register_training
    register_training(commands)
    return p


def secret(args):
    if args.password_stdin:
        value = sys.stdin.readline(1026)
        if not value or len(value) > 1025:
            raise SaaSError('invalid_input', 'Senha ausente ou acima do limite de leitura.')
        return value.rstrip('\r\n')
    value = getpass.getpass('Senha: ')
    if args.command != 'login' and value != getpass.getpass('Repita a senha: '):
        raise SaaSError('invalid_input', 'As senhas diferem.')
    return value


def session_path(args):
    return (args.session_file if args.session_file is not None else args.state/'session.token').absolute()


def private_parent(path):
    outside_code(path)
    import stat
    info = path.parent.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise SaaSError('unsafe_state', 'O arquivo de sessão precisa ficar em diretório privado 0700, sem symlink.')


def read_session(path):
    try:
        private_parent(path);private_file(path)
        with path.open() as f:
            value = f.read(129).strip()
    except FileNotFoundError:
        raise SaaSError('login_required', 'Sessão não encontrada; execute login.') from None
    except UnicodeError:
        raise authentication_failed() from None
    if not re.fullmatch(r'[A-Za-z0-9_-]{43}', value):
        raise authentication_failed()
    return value


def save_session(path, token):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    private_parent(path)
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    except FileExistsError:
        raise SaaSError('session_file_exists', 'Já existe um arquivo de sessão. Faça logout ou escolha outro --session-file.') from None
    try:
        with os.fdopen(fd, 'w') as f:
            f.write(token+'\n');f.flush();os.fsync(f.fileno())
    except BaseException:
        path.unlink(missing_ok=True)
        raise


def execute(args):
    service = SaaS(args.state)
    if args.command == 'init':
        return service.bootstrap(args.name, secret(args))
    if args.command == 'recover-platform':
        if not args.confirm:
            raise SaaSError('confirmation_required', 'Recuperação local exige --confirm e acesso à conta do sistema proprietária do estado.')
        return service.recover_platform(args.name, secret(args))
    if args.command in ('monitor-worker','training-worker'):
        if args.command=='training-worker':
            from .training.cli import execute as training_execute
            return training_execute(service,None,args)
        from .cli_operations import execute as operations_execute
        return operations_execute(service,None,args)
    path = session_path(args)
    if args.command == 'login':
        token = service.auth.login(args.name, secret(args), args.organization)
        if token is None:
            raise authentication_failed()
        try:
            save_session(path, token)
        except BaseException:
            service.auth.logout(token)
            raise
        return dict(session_file=str(path), expires_in_seconds=service.auth.ttl, user=service.whoami(token))
    token = read_session(path)
    if args.command.startswith('training-'):
        from .training.cli import execute as training_execute
        return training_execute(service,token,args)
    if args.command == 'logout':
        service.auth.logout(token);path.unlink();return dict(logged_out=True)
    if args.command == 'whoami':
        return service.whoami(token)
    if args.command == 'org-create':
        return service.create_organization(token,args.name)
    if args.command == 'org-list':
        return service.organizations(token,args.after)
    if args.command == 'org-show':
        return service.organization(token,args.organization)
    if args.command == 'org-state':
        return service.set_organization_active(token,args.organization,args.status=='active')
    if args.command == 'user-add':
        return service.create_user(token,args.organization,args.name,args.role,secret(args))
    if args.command == 'user-list':
        return service.users(token,args.organization,args.after)
    if args.command == 'user-state':
        return service.set_user_active(token,args.organization,args.user,args.status=='active')
    if args.command == 'user-role':
        return service.set_role(token,args.organization,args.user,args.role)
    if args.command == 'user-reset-password':
        return service.reset_password(token,args.organization,args.user,secret(args))
    if args.command == 'audit':
        return service.events(token,args.organization,args.after)
    from .cli_operations import execute as operations_execute
    return operations_execute(service,token,args)


LABELS = dict(id='ID',name='Nome',role='Papel',organization_id='Organização',active='Ativo',next_after='Próximo cursor',session_file='Arquivo privado da sessão',expires_in_seconds='Validade em segundos',sessions_revoked='Sessões revogadas',logged_out='Sessão encerrada')


def human(value):
    if isinstance(value, dict):
        for key, item in value.items():
            if key == 'items':
                if not item:
                    print('Nenhum registro.')
                for row in item:
                    print(' | '.join(LABELS.get(k,k)+': '+str(v) for k,v in row.items()))
            elif isinstance(item, dict):
                human(item)
            elif isinstance(item,list):
                for row in item:
                    if isinstance(row,dict):human(row)
                    else:print(str(row))
            elif item is not None:
                print(LABELS.get(key,key)+': '+str(item))


def main(argv=None):
    os.umask(0o077)
    args = parser().parse_args(argv)
    try:
        result = execute(args)
    except SaaSError as exc:
        if args.json:
            print(json.dumps(dict(schema='sg.saas.cli.v1',ok=False,error=dict(code=exc.code,message=str(exc))),ensure_ascii=False))
        else:
            print('Erro: '+str(exc),file=sys.stderr)
        return 1
    except (OSError, sqlite3.Error):
        message = 'Falha ao acessar o estado local. Confira permissões, espaço e disponibilidade; preserve o banco.'
        if args.json:
            print(json.dumps(dict(schema='sg.saas.cli.v1',ok=False,error=dict(code='storage_error',message=message))))
        else:
            print('Erro: '+message,file=sys.stderr)
        return 1
    except (ValueError, TypeError, KeyError, ImportError):
        message = 'Configuração ou operação inválida. Confira os pré-requisitos, preserve o estado e consulte o guia de operações.'
        if args.json:
            print(json.dumps(dict(schema='sg.saas.cli.v1',ok=False,error=dict(code='invalid_operation',message=message)),ensure_ascii=False))
        else:
            print('Erro: '+message,file=sys.stderr)
        return 1
    except (EOFError, KeyboardInterrupt):
        print('Operação cancelada.',file=sys.stderr);return 130
    if args.json:
        print(json.dumps(dict(schema='sg.saas.cli.v1',ok=True,command=args.command,result=result),ensure_ascii=False))
    else:
        from .cli_operations import present
        if not present(result,args.command):
            print('Operação concluída.');human(result)
    return 0
