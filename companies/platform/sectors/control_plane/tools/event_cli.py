"""Human terminal views and authenticated acknowledgement over the existing event store."""
import getpass
import json
import re
import sys

from controller_auth import Auth
from security_events import EventStore, human_time

ACTIONS = ('status', 'alerts', 'events', 'ack')
EVENT_NAMES = dict(auth_failure='Falha SSH', privileged_session='Sessão sudo',
                   firewall_drop='Recusa do firewall', file_changed='Arquivo alterado',
                   admin_changed='Administradores alterados', listener_opened='Nova porta TCP',
                   sensor_started='Sensor iniciado')


def plain(value):
    """Never send terminal controls or invisible formatting from observations to a TTY."""
    return ''.join(c if c.isprintable() else '\\u%04x' % ord(c) for c in str(value))


def source_lines(coverage):
    names = dict(journal='Registros do sistema', administrators='Administradores', listeners='Portas TCP')
    def status(value):
        if value == 'available':
            return 'disponível'
        return 'parcial' if str(value).startswith('partial') else 'indisponível'
    for name, value in coverage.items():
        if isinstance(value, dict):
            for path, state in value.items():
                yield f'  {plain(path)}: {status(state)}'
        else:
            yield f'  {plain(names.get(name, name))}: {status(value)}'


def incomplete(coverage):
    if not coverage:
        return True
    return any(incomplete(v) if isinstance(v, dict) else v != 'available' for v in coverage.values())


def select_machine(machines, query):
    if not query:
        return None
    # A pinned ID takes precedence; a display name must be unambiguous.
    exact = [m for m in machines if m['server'] == query]
    matches = exact or [m for m in machines if m['name'] == query]
    if len(matches) != 1:
        raise ValueError('Máquina ausente ou nome ambíguo; use o ID exibido em status')
    return matches[0]['server']


def document(store, args):
    doc = store.document()
    server = select_machine(doc['machines'], args.machine)
    machines = [m for m in doc['machines'] if server is None or m['server'] == server]
    alerts = [a for a in doc['alerts'] if (server is None or a['server'] == server)
              and (args.alert_state == 'all' or a['state'] == args.alert_state)
              and (args.severity == 'all' or a['severity'] == args.severity)]
    if args.action == 'status':
        # Status always counts all open alerts, independently of list filters/limits.
        pending = sum(a['state'] == 'open' and (server is None or a['server'] == server) for a in doc['alerts'])
        attention = not machines or pending > 0 or any(not m['fresh'] or incomplete(m['coverage']) for m in machines)
        return dict(schema=1, action='status', generated_at=doc['generated_at'], machines=machines,
                    open_alerts=pending, attention_required=attention, retention=doc['retention'])
    records = alerts[:args.limit] if args.action == 'alerts' else store.recent_events(server, args.limit)
    return dict(schema=1, action=args.action, generated_at=doc['generated_at'], machines=machines,
                records=records, limit=args.limit)


def text_view(doc):
    lines = ['Server Guardian — Central de eventos', 'Gerado: ' + human_time(doc['generated_at'])]
    names = {m['server']: m['name'] for m in doc['machines']}
    if doc['action'] == 'status':
        lines.append(f"Alertas abertos: {doc['open_alerts']}")
        if not doc['machines']:
            lines.append('Nenhuma coleta recebida. Habilite o sensor e colete o grupo.')
        for machine in doc['machines']:
            state = 'coleta recente' if machine['fresh'] else 'coleta indisponível ou desatualizada'
            lines += ['', f"{plain(machine['name'])} — {state}", 'ID: ' + plain(machine['server']),
                      'Última coleta: ' + human_time(machine['collected'])]
            lines.extend(source_lines(machine['coverage']))
        lines.append('\nUma coleta recente não comprova cobertura completa ou ausência de invasão.')
    elif doc['action'] == 'alerts':
        if not doc['records']:
            lines.append('Nenhum alerta corresponde aos filtros. Confira também status e cobertura.')
        for alert in doc['records']:
            state = 'aberto' if alert['state'] == 'open' else 'leitura confirmada'
            severity = {'high': 'alta', 'medium': 'média'}.get(alert['severity'], alert['severity'])
            lines += ['', f"{plain(alert['title'])} — prioridade {plain(severity)} — {state}",
                      f"Máquina: {plain(names.get(alert['server'], alert['server']))} | {human_time(alert['at'])}",
                      'Origem: ' + plain(alert['subject']), 'ID: ' + plain(alert['id']), plain(alert['advice'])]
            if alert['actor']:
                lines.append(f"Confirmado por {plain(alert['actor'])}: {human_time(alert['acknowledged'])}")
    else:
        if not doc['records']:
            lines.append('Nenhum evento corresponde aos filtros; isso não comprova ausência de ocorrências.')
        for event in doc['records']:
            lines += ['', f"{human_time(event['at'])} | {plain(names.get(event['server'], event['server']))} | {plain(EVENT_NAMES.get(event['kind'], event['kind']))}",
                      plain(event['subject']) + ': ' + plain(event['info'])]
    return '\n'.join(lines)


def acknowledge(store, args):
    if not args.auth_db or not args.user or not re.fullmatch(r'[A-Za-z0-9_.-]{1,64}', args.user):
        raise ValueError('ack exige --auth-db e --user de um operador cadastrado')
    if not args.alert or not re.fullmatch('[0-9a-f]{64}', args.alert):
        raise ValueError('Informe --alert com o ID completo exibido em alerts')
    if not args.auth_db.is_file():
        raise ValueError('Banco de autenticação não encontrado; cadastre o operador primeiro')
    auth = Auth(args.auth_db)
    if args.password_stdin:
        if sys.stdin.isatty():
            raise ValueError('Use o prompt interativo ou redirecione a senha pela entrada padrão')
        password = sys.stdin.read(1026)
        if password.endswith('\n'):
            password = password[:-1]
            if password.endswith('\r'):
                password = password[:-1]
    else:
        password = getpass.getpass('Senha do operador: ')
    if not password or len(password) > 1024 or '\n' in password or '\r' in password:
        raise ValueError('Entrada de senha inválida')
    token = auth.login(args.user, password)
    if token is None:
        print('Credenciais inválidas ou acesso temporariamente bloqueado.', file=sys.stderr)
        return 3
    try:
        user = auth.session(token)
        if user is None or user['role'] != 'operator':
            auth.event(args.user, 'acknowledge_cli', args.alert, 'denied')
            print('A confirmação exige o papel operator.', file=sys.stderr)
            return 3
        doc = store.document()
        server = select_machine(doc['machines'], args.machine)
        alert = next((a for a in doc['alerts'] if a['id'] == args.alert and (server is None or a['server'] == server)), None)
        if alert is None:
            auth.event(user['name'], 'acknowledge_cli', args.alert, 'not_found')
            print('Alerta não encontrado no escopo solicitado.', file=sys.stderr)
            return 4
        changed = store.acknowledge(args.alert, user['name'])
        auth.event(user['name'], 'acknowledge_cli', args.alert, 'success' if changed else 'unchanged')
        result = dict(schema=1, action='ack', id=args.alert, changed=changed,
                      meaning='Confirmação de leitura; não altera nem corrige o sistema monitorado.')
        print(json.dumps(result, ensure_ascii=False) if args.format == 'json' else
              ('Leitura confirmada.' if changed else 'Este alerta já tinha leitura confirmada.') + '\n' + result['meaning'])
        return 0
    finally:
        auth.logout(token)


def run(args):
    if args.journal is None:
        raise ValueError('Informe --journal com o mesmo journal utilizado pelo Controller')
    store = EventStore(args.journal.parent / 'security-events.sqlite')
    if args.action == 'ack':
        return acknowledge(store, args)
    doc = document(store, args)
    print(json.dumps(doc, ensure_ascii=False, indent=2) if args.format == 'json' else text_view(doc))
    return 2 if args.check and doc.get('attention_required', False) else 0
