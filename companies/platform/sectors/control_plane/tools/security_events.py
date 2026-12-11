"""Validated observations from the existing signed audit channel; no public ingest API."""
from contextlib import contextmanager
from datetime import datetime, timezone
from html import escape
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import sqlite3
import stat
import time
from uuid import UUID

# Compatible with collectors that already accept signed file_changed events.
FILE_UNAVAILABLE_INFO = 'Arquivo antes legível ficou indisponível para o sensor.'

KINDS = {'auth_failure', 'privileged_session', 'firewall_drop', 'file_changed',
         'admin_changed', 'listener_opened', 'sensor_started'}
LABELS = {'ssh_burst': ('high', 'Falhas SSH repetidas', 'Revise a origem e o acesso SSH antes de alterar o firewall.'),
          'admin_changed': ('high', 'Administradores alterados', 'Confirme a mudança com o responsável pela máquina.'),
          'file_changed': ('medium', 'Arquivo monitorado alterado', 'Compare com uma mudança autorizada; não restaure automaticamente.'),
          'listener_opened': ('medium', 'Nova porta TCP', 'Confirme endereço, aplicação e necessidade da exposição.'),
          'file_unavailable': ('medium', 'Arquivo monitorado ficou indisponível', 'Confira se o arquivo existe e se a conta do Agent conserva acesso.'),
          'gap': ('medium', 'Lacuna na coleta', 'Confira o Agent e a retenção; parte do intervalo não está disponível.')}


def validate(batch, now):
    if not isinstance(batch, dict) or len(json.dumps(batch).encode()) > 24000 or batch.get('schema') != 1:
        raise ValueError('Invalid event batch')
    if batch == {'schema': 1, 'status': 'unavailable'}:
        return None
    if not isinstance(batch.get('epoch'), str):
        raise ValueError('Invalid sensor identity')
    UUID(batch['epoch'])
    if type(batch.get('collected_at')) is not int or not now - 30 * 86400 <= batch['collected_at'] <= now + 30:
        raise ValueError('Invalid collection time')
    if batch.get('capacity') != 64 or type(batch.get('next_seq')) is not int or batch['next_seq'] < 1:
        raise ValueError('Invalid sequence')
    events = batch.get('events')
    if not isinstance(events, list) or len(events) > 64 or not isinstance(batch.get('coverage'), dict):
        raise ValueError('Invalid coverage or capacity')
    if len(json.dumps(batch['coverage'])) > 2048:
        raise ValueError('Oversized coverage')
    if not events and batch['next_seq'] != 1:
        raise ValueError('Missing events')
    prior = 0
    for event in events:
        if not isinstance(event, dict) or set(event) != {'seq', 'at', 'kind', 'subject', 'info'}:
            raise ValueError('Invalid event')
        seq, at = event['seq'], event['at']
        if type(seq) is not int or not prior < seq < batch['next_seq'] or (prior and seq != prior + 1):
            raise ValueError('Invalid event order')
        if type(at) is not int or not 0 <= at <= now + 30 or event['kind'] not in KINDS:
            raise ValueError('Invalid event timestamp or kind')
        for key, limit in [('subject', 96), ('info', 120)]:
            if not isinstance(event[key], str) or len(event[key]) > limit or any(ord(c) < 32 for c in event[key]):
                raise ValueError('Invalid event text')
        if event['kind'] == 'auth_failure':
            ipaddress.ip_address(event['subject'])
        prior = seq
    if events and events[-1]['seq'] != batch['next_seq'] - 1:
        raise ValueError('Incomplete tail')
    return batch


class EventStore:
    """Per-Controller bounded local store. Authenticated callers supply the pinned server ID."""
    def __init__(self, path, clock=time.time):
        self.path, self.clock = Path(path), clock
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        parent = self.path.parent.lstat()
        if not stat.S_ISDIR(parent.st_mode) or parent.st_uid != os.getuid() or parent.st_mode & 0o077:
            raise ValueError('Use a private owned events directory')
        if self.path.exists() or self.path.is_symlink():
            info = self.path.lstat()
            if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077 or info.st_nlink != 1:
                raise ValueError('Use a private owned events database')
        fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600) if not self.path.exists() else None
        if fd is not None:
            os.close(fd)
        with self.connect() as db:
            db.executescript('''CREATE TABLE IF NOT EXISTS machines (
                server TEXT PRIMARY KEY, name TEXT NOT NULL, epoch TEXT, seq INTEGER NOT NULL DEFAULT 0,
                collected INTEGER, contact INTEGER, status TEXT, coverage TEXT);
                CREATE TABLE IF NOT EXISTS events (
                server TEXT, epoch TEXT, seq INTEGER, at INTEGER, kind TEXT, subject TEXT, info TEXT,
                PRIMARY KEY(server,epoch,seq));
                CREATE TABLE IF NOT EXISTS alerts (
                id TEXT PRIMARY KEY, server TEXT, rule TEXT, subject TEXT, at INTEGER, severity TEXT,
                title TEXT, advice TEXT, state TEXT DEFAULT 'open', actor TEXT, acknowledged INTEGER);
                CREATE INDEX IF NOT EXISTS event_window ON events(server,kind,subject,at);''')

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=5)
        db.row_factory = sqlite3.Row
        db.execute('PRAGMA max_page_count=4096')
        try:
            with db:
                yield db
        finally:
            db.close()

    def alert(self, db, server, rule, subject, at, fingerprint):
        severity, title, advice = LABELS[rule]
        key = hashlib.sha256(json.dumps([server, rule, fingerprint]).encode()).hexdigest()
        db.execute('INSERT OR IGNORE INTO alerts(id,server,rule,subject,at,severity,title,advice) VALUES (?,?,?,?,?,?,?,?)',
                   (key, server, rule, subject, at, severity, title, advice))

    def file_coverage(self, db, server, previous, batch, recorded_losses):
        earlier = json.loads(previous['coverage'] or '{}').get('files')
        current = batch['coverage'].get('files')
        if not isinstance(earlier, dict) or not isinstance(current, dict):
            return
        for path, state in current.items():
            if path in recorded_losses or state != 'unavailable' or earlier.get(path) != 'available':
                continue
            if not isinstance(path, str) or not path.startswith('/') or len(path) > 96 or not path.isprintable():
                continue
            fingerprint = [batch['epoch'], batch['collected_at'], batch['next_seq'], path]
            self.alert(db, server, 'file_unavailable', path, batch['collected_at'], fingerprint)

    def ingest(self, server, name, batch):
        now = int(self.clock())
        try:
            checked = validate(batch, now)
        except (ValueError, KeyError, TypeError):
            self.failure(server, name, 'invalid_batch')
            raise ValueError('Invalid signed sensor data') from None
        if checked is None:
            self.failure(server, name, 'unavailable')
            return
        epoch, events = batch['epoch'], batch['events']
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            previous = db.execute('SELECT * FROM machines WHERE server=?', (server,)).fetchone()
            last = previous['seq'] if previous and previous['epoch'] == epoch else 0
            # Older responses cannot roll the coverage or sequence backwards.
            if previous and previous['epoch'] == epoch and batch['next_seq'] - 1 < last:
                return
            if previous and previous['epoch'] == epoch:
                if batch['next_seq'] - 1 == last and batch['collected_at'] < previous['collected']:
                    return
                recorded_losses = {e['subject'] for e in events if e['seq'] > last
                                   and e['kind'] == 'file_changed' and e['info'] == FILE_UNAVAILABLE_INFO}
                self.file_coverage(db, server, previous, batch, recorded_losses)
            if previous and previous['epoch'] and previous['epoch'] != epoch:
                self.alert(db, server, 'gap', 'Sensor reiniciado com novo estado', now, epoch)
            if events and events[0]['seq'] > last + 1:
                self.alert(db, server, 'gap', 'Retenção do Agent excedida', now, [epoch, events[0]['seq']])
            for event in events:
                if event['seq'] <= last:
                    continue
                inserted = db.execute('INSERT OR IGNORE INTO events VALUES (?,?,?,?,?,?,?)',
                                     (server, epoch, event['seq'], event['at'], event['kind'], event['subject'], event['info'])).rowcount
                if not inserted:
                    continue
                rule = event['kind']
                if rule == 'file_changed' and event['info'] == FILE_UNAVAILABLE_INFO:
                    rule = 'file_unavailable'
                if rule in ('admin_changed', 'file_changed', 'file_unavailable', 'listener_opened'):
                    self.alert(db, server, rule, event['subject'], event['at'], [epoch, event['seq']])
                if rule == 'auth_failure':
                    # Count a sliding five-minute window, including late arriving records.
                    times = [r[0] for r in db.execute('SELECT at FROM events WHERE server=? AND kind=? AND subject=? AND at BETWEEN ? AND ? ORDER BY at',
                             (server, rule, event['subject'], event['at'] - 300, event['at'] + 300))]
                    burst = any(times[i + 4] - times[i] <= 300 for i in range(max(0, len(times) - 4)))
                    prior = db.execute("SELECT at FROM alerts WHERE server=? AND rule='ssh_burst' AND subject=? ORDER BY at DESC LIMIT 1", (server, event['subject'])).fetchone()
                    if burst and (not prior or event['at'] - prior['at'] > 300):
                        self.alert(db, server, 'ssh_burst', event['subject'], event['at'], [epoch, event['seq']])
            db.execute('INSERT OR REPLACE INTO machines VALUES (?,?,?,?,?,?,?,?)',
                       (server, str(name)[:128], epoch, batch['next_seq'] - 1, batch['collected_at'], now, 'received', json.dumps(batch['coverage'])))
            self.trim(db, now)

    def failure(self, server, name, status='connection_failed'):
        with self.connect() as db:
            db.execute('INSERT INTO machines(server,name,status) VALUES (?,?,?) ON CONFLICT(server) DO UPDATE SET name=excluded.name,status=excluded.status',
                       (server, str(name)[:128], status))

    def trim(self, db, now):
        db.execute('DELETE FROM events WHERE at < ?', (now - 7 * 86400,))
        db.execute('DELETE FROM events WHERE rowid NOT IN (SELECT rowid FROM events ORDER BY at DESC,rowid DESC LIMIT 10000)')
        db.execute('DELETE FROM alerts WHERE at < ?', (now - 30 * 86400,))
        db.execute('DELETE FROM alerts WHERE rowid NOT IN (SELECT rowid FROM alerts ORDER BY at DESC,rowid DESC LIMIT 2000)')

    def acknowledge(self, alert_id, actor):
        with self.connect() as db:
            changed = db.execute("UPDATE alerts SET state='acknowledged',actor=?,acknowledged=? WHERE id=? AND state='open'", (actor, int(self.clock()), alert_id)).rowcount
            return bool(changed)

    def recent_events(self, server=None, limit=50):
        if type(limit) is not int or not 1 <= limit <= 200:
            raise ValueError('Use a limit between 1 and 200')
        with self.connect() as db:
            self.trim(db, int(self.clock()))
            where, params = (' WHERE server=?', [server]) if server is not None else ('', [])
            return [dict(row) for row in db.execute(
                'SELECT * FROM events' + where + ' ORDER BY at DESC,rowid DESC LIMIT ?', params + [limit])]

    def document(self):
        now = int(self.clock())
        with self.connect() as db:
            self.trim(db, now)
            machines = [dict(row) for row in db.execute('SELECT * FROM machines ORDER BY name')]
            for machine in machines:
                machine['coverage'] = json.loads(machine['coverage'] or '{}')
                machine['fresh'] = bool(machine['status'] == 'received' and machine['collected'] and now - machine['collected'] <= 180 and machine['contact'] and now - machine['contact'] <= 180)
            return dict(schema=1, generated_at=now, machines=machines,
                        alerts=[dict(row) for row in db.execute('SELECT * FROM alerts ORDER BY at DESC,id LIMIT 2000')],
                        events=[dict(row) for row in db.execute('SELECT * FROM events ORDER BY at DESC,rowid DESC LIMIT 200')],
                        retention=dict(events_days=7, events_max=10000, alerts_days=30, alerts_max=2000, agent_events_max=64),
                        limitations=['Observações limitadas às fontes e permissões declaradas; não constitui prova de ausência de invasão.', 'Não bloqueia IPs nem altera firewall, contas ou serviços.'])


def human_time(value):
    return datetime.fromtimestamp(value, timezone.utc).strftime('%d/%m/%Y %H:%M:%S UTC') if value else 'Ainda não recebida'


def render(doc, token, operator, style):
    event_labels = dict(auth_failure='Falha de autenticação SSH', privileged_session='Sessão administrativa',
                        firewall_drop='Pacote recusado pelo firewall', file_changed='Arquivo alterado',
                        admin_changed='Administradores alterados', listener_opened='Nova porta TCP',
                        sensor_started='Início do monitoramento')
    source_labels = dict(journal='Registros do sistema', files='Arquivos monitorados',
                         administrators='Administradores', listeners='Portas TCP')
    def source_status(value):
        if value == 'available':
            return 'Disponível'
        if str(value).startswith('partial'):
            return 'Parcial — há lacunas ou limite de leitura; confira o Agent'
        return 'Indisponível — confira permissões e ferramentas no Agent'
    out = [f'<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Eventos · Server Guardian</title><style>{style}</style><header>Server Guardian · Controller</header><main><h1>Central de eventos e alertas</h1><nav><a href="/">Frota</a> <a href="/security">Atualizar</a> <a href="/security/export">Exportar JSON</a></nav><p>Observações para revisão humana. Confirmar um alerta registra sua leitura; não corrige a causa.</p><h2>Cobertura</h2>']
    if not doc['machines']:
        out.append('<p>Nenhuma coleta recebida. No Agent, habilite guardian-eventos.py sensor-enable e o temporizador. Depois colete o grupo pelo Controller. Consulte docs/CENTRAL-DE-EVENTOS.md.</p>')
    for machine in doc['machines']:
        state = 'Coleta recente — confira as fontes abaixo' if machine['fresh'] else 'Coleta indisponível ou desatualizada'
        out.append(f'<article><h3>{escape(machine["name"])}</h3><p>{state}</p><p>Última coleta: {human_time(machine["collected"])}</p><ul>')
        for name, value in machine['coverage'].items():
            if isinstance(value, dict):
                for filename, status in value.items():
                    out.append(f'<li>{escape(str(filename))}: {source_status(status)}</li>')
            else:
                out.append(f'<li>{escape(source_labels.get(name, name))}: {source_status(value)}</li>')
        out.append('</ul></article>')
    out.append('<h2>Alertas</h2>')
    if not doc['alerts']:
        out.append('<p>Nenhum alerta armazenado. Confira a cobertura antes de concluir que não houve ocorrências.</p>')
    names = {m['server']: m['name'] for m in doc['machines']}
    for alert in doc['alerts']:
        severity = {'high': 'Prioridade alta', 'medium': 'Prioridade média'}.get(alert['severity'], alert['severity'])
        state = 'Leitura confirmada' if alert['state'] == 'acknowledged' else 'Aguardando revisão'
        out.append(f'<article><h3>{escape(alert["title"])}</h3><p>{escape(names.get(alert["server"], alert["server"]))} · {escape(severity)} · {human_time(alert["at"])}</p><p>{escape(alert["subject"])}</p><p>{escape(alert["advice"])}</p><p>{state}</p>')
        if operator and alert['state'] == 'open':
            out.append(f'<form method="post" action="/security/ack"><input type="hidden" name="token" value="{escape(token, quote=True)}"><input type="hidden" name="id" value="{alert["id"]}"><button>Confirmar leitura</button></form>')
        out.append('</article>')
    out.append('<h2>Eventos recentes</h2><div class="scroll"><table><tr><th>Horário</th><th>Máquina</th><th>Tipo</th><th>Origem</th><th>Descrição</th></tr>')
    for event in doc['events']:
        values = [human_time(event['at']), names.get(event['server'], event['server']), event_labels.get(event['kind'], event['kind']), event['subject'], event['info']]
        out.append('<tr>' + ''.join('<td>' + escape(str(value)) + '</td>' for value in values) + '</tr>')
    return ''.join(out) + '</table></div><p>Retenção: até 64 eventos no Agent; até 7 dias/10.000 eventos e 30 dias/2.000 alertas no Controller. Não há bloqueio automático.</p></main></html>'
