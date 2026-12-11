"""Run an explicitly selected incident operation on the operator's Controller."""
import argparse
import json
import sqlite3
import time
from pathlib import Path

from ...api import incidents, session


def watch(service, token, cases, interval):
    previous = dict.fromkeys(cases)
    try:
        while previous:
            for identifier, last in list(previous.items()):
                try:
                    result = service.alerts(token, identifier)
                except PermissionError:
                    print(json.dumps(dict(case_id=identifier, status='access_ended')), flush=True)
                    del previous[identifier]
                    continue
                if result != last:
                    print(json.dumps(result, ensure_ascii=False), flush=True)
                    previous[identifier] = result
            if previous:
                time.sleep(interval)
    except KeyboardInterrupt:
        return 0
    return 1


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--state', type=Path, required=True)
    parser.add_argument('--platform-state', type=Path, required=True)
    parser.add_argument('--session-file', type=Path, required=True)
    commands = parser.add_subparsers(dest='command', required=True)
    opening = commands.add_parser('open')
    for field in ('organization', 'machine', 'ticket', 'summary', 'expires-at'):
        opening.add_argument('--' + field, required=True)
    for command in ('show', 'collect', 'note', 'alerts'):
        commands.add_parser(command).add_argument('case')
    commands.choices['alerts'].add_argument('--texto', action='store_true',
        help='Mostrar a máquina, horário da coleta e alertas em linguagem de operador.')
    note = commands.choices['note']
    note.add_argument('--phase', choices=('triage', 'containment', 'recovery', 'close'), required=True)
    note.add_argument('--note', required=True)
    stream = commands.add_parser('watch', help='Exibir mudanças nas observações em JSON por linha.')
    stream.add_argument('cases', nargs='+')
    stream.add_argument('--interval', type=int, default=5, choices=range(2, 61), metavar='2–60')
    args = parser.parse_args(argv)
    if args.command == 'watch' and len(args.cases) > 32:
        parser.error('Acompanhe até 32 casos por terminal.')
    try:
        token = session(args.session_file)
        service = incidents(args.state, args.platform_state)
        match args.command:
            case 'open':
                result = service.open(token, args.organization, args.machine, args.ticket,
                                      args.summary, args.expires_at)
            case 'show':
                result = service.show(token, args.case)
            case 'collect':
                result = service.collect(token, args.case)
            case 'alerts':
                result = service.alerts(token, args.case)
            case 'watch':
                return watch(service, token, args.cases, args.interval)
            case 'note':
                result = service.note(token, args.case, args.phase, args.note)
    except (ValueError, OSError, sqlite3.Error) as exc:
        parser.exit(1, f'Operação recusada ou indisponível ({type(exc).__name__}).\n')
    if args.command == 'alerts' and args.texto:
        from datetime import datetime, timezone
        health = {'verified': 'Coleta verificada', 'stale': 'Coleta atrasada',
                  'unavailable': 'Coleta indisponível'}
        at = result['last_verified']
        stamp = datetime.fromtimestamp(at, timezone.utc).isoformat() if at is not None else 'sem registro'
        print(f"{result['machine_name']} · {health[result['health']]} · {stamp}")
        print(f"{len(result['active'])} alertas ativos")
        for issue in result['active']:
            print(f"  {issue}")
        return 0
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return int(result.get('status') == 'unavailable')


if __name__ == '__main__':
    raise SystemExit(main())
