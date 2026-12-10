"""Manage the opt-in local sensor and poll verified group audits."""
import argparse
import json
import os
import sqlite3
from pathlib import Path
import subprocess
import sys

from sg00.event_sensor import Sensor, private_directory


def unit_argument(value):
    value = str(value)
    if any(ord(c) < 32 for c in value):
        raise ValueError('Invalid service argument')
    return '"' + value.replace('\\', '\\\\').replace('"', '\\"').replace('%', '%%').replace('$', '$$') + '"'


def units(role, state, groups, journal):
    root = Path(__file__).absolute().parents[1]
    argv = [sys.executable, str(root / 'guardian-eventos.py')]
    if role == 'sensor':
        argv += ['sensor-once', '--state', str(state.resolve())]
    else:
        if not groups or journal is None:
            raise ValueError('Controller requires groups and --journal')
        argv += ['controller-once', '--journal', str(journal.resolve())] + [str(g.resolve()) for g in groups]
    service = '[Unit]\nDescription=Server Guardian event ' + role + '\n[Service]\nType=oneshot\nUMask=0077\nNoNewPrivileges=yes\nTimeoutStartSec=300\nExecStart=' + ' '.join(map(unit_argument, argv)) + '\n'
    timer = '[Unit]\nDescription=Collect Server Guardian events each minute\n[Timer]\nOnBootSec=30s\nOnUnitInactiveSec=60s\nAccuracySec=5s\n[Install]\nWantedBy=timers.target\n'
    return service, timer


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['sensor-enable', 'sensor-once', 'sensor-disable', 'controller-once', 'timer-install', 'timer-remove', 'export', 'status', 'alerts', 'events', 'ack'])
    parser.add_argument('groups', nargs='*', type=Path)
    parser.add_argument('--state', type=Path, default=Path.home() / '.local/state/server-guardian-agent')
    parser.add_argument('--journal', type=Path)
    parser.add_argument('--role', choices=['sensor', 'controller'], default='sensor')
    parser.add_argument('--format', choices=['text', 'json'], default='text', help='Formato de status/alerts/events/ack; export mantém JSON')
    parser.add_argument('--machine', help='ID ou nome único da máquina')
    parser.add_argument('--limit', type=int, default=50)
    parser.add_argument('--alert-state', choices=['all', 'open', 'acknowledged'], default='all')
    parser.add_argument('--severity', choices=['all', 'high', 'medium'], default='all')
    parser.add_argument('--check', action='store_true', help='status retorna 2 se houver pendências')
    parser.add_argument('--auth-db', type=Path)
    parser.add_argument('--user')
    parser.add_argument('--alert', help='ID completo do alerta a confirmar')
    parser.add_argument('--password-stdin', action='store_true', help='Leia a senha da entrada padrão; padrão: prompt protegido')
    args = parser.parse_intermixed_args(argv)
    if not 1 <= args.limit <= 200:
        parser.error('--limit deve estar entre 1 e 200')
    if args.check and args.action != 'status':
        parser.error('--check só pode ser usado com status')
    os.umask(0o077)
    try:
        from event_cli import ACTIONS, run
        if args.action in ACTIONS:
            return run(args)
        marker = args.state / 'security-events.enabled'
        if args.action == 'sensor-enable':
            private_directory(args.state)
            sensor = Sensor(args.state / 'security-events')
            try:
                result = sensor.tick()
            finally:
                sensor.close()
            marker.write_text('schema=1\n')
        elif args.action == 'sensor-once':
            if not marker.is_file():
                raise ValueError('Sensor disabled: run sensor-enable first')
            sensor = Sensor(args.state / 'security-events')
            try:
                result = sensor.tick()
            finally:
                sensor.close()
        elif args.action == 'sensor-disable':
            marker.unlink(missing_ok=True)
            result = dict(status='disabled', data_preserved=True, note='Remove the sensor timer separately if installed')
        elif args.action == 'controller-once':
            if not args.groups or args.journal is None:
                raise ValueError('Supply groups and --journal')
            from fleet_service import fleet_document
            results = []
            for group in args.groups:
                try:
                    _, ok = fleet_document(group, args.journal, 'collect')
                    results.append(dict(group=str(group), collected=ok))
                except (OSError, ValueError) as error:
                    results.append(dict(group=str(group), collected=False, error=type(error).__name__))
            result = dict(results=results)
            print(json.dumps(result, ensure_ascii=False))
            return 0 if all(r['collected'] for r in results) else 2
        elif args.action == 'export':
            if args.journal is None:
                raise ValueError('Supply --journal')
            from security_events import EventStore
            result = EventStore(args.journal.parent / 'security-events.sqlite').document()
        else:
            directory = Path.home() / '.config/systemd/user'
            name = 'server-guardian-events-' + args.role
            paths = [directory / (name + suffix) for suffix in ('.service', '.timer')]
            if args.action == 'timer-install':
                contents = units(args.role, args.state, args.groups, args.journal)
                directory.mkdir(parents=True, exist_ok=True)
                for path, content in zip(paths, contents):
                    if path.exists() or path.is_symlink():
                        raise ValueError('Unit already exists; inspect and remove before replacing')
                created = []
                try:
                    for path, content in zip(paths, contents):
                        with path.open('x') as stream:
                            created.append(path)
                            stream.write(content)
                    subprocess.run(['systemctl', '--user', 'daemon-reload'], check=True)
                    subprocess.run(['systemctl', '--user', 'enable', '--now', name + '.timer'], check=True)
                except (OSError, subprocess.SubprocessError):
                    subprocess.run(['systemctl', '--user', 'disable', '--now', name + '.timer'], check=False, capture_output=True)
                    for path in created:
                        path.unlink(missing_ok=True)
                    subprocess.run(['systemctl', '--user', 'daemon-reload'], check=False, capture_output=True)
                    raise
            else:
                subprocess.run(['systemctl', '--user', 'disable', '--now', name + '.timer'], check=True)
                subprocess.run(['systemctl', '--user', 'stop', name + '.service'], check=True)
                for path in paths:
                    path.unlink(missing_ok=True)
                subprocess.run(['systemctl', '--user', 'daemon-reload'], check=True)
            result = dict(status=args.action, role=args.role, data_preserved=True)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (OSError, ValueError, sqlite3.Error, EOFError, subprocess.SubprocessError) as error:
        print('Operação interrompida: ' + str(error), file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
