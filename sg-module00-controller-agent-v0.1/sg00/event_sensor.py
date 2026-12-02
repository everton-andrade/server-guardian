"""Bounded, read-only Debian/Linux observations. Never stores raw log messages."""
import grp
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import re
import sqlite3
import stat
import subprocess
import time
import uuid

CAPACITY = 64
FILES = ('/etc/passwd', '/etc/group', '/etc/ssh/sshd_config', '/etc/sudoers')
KINDS = {'auth_failure', 'privileged_session', 'firewall_drop', 'file_changed',
         'admin_changed', 'listener_opened', 'sensor_started'}


def private_directory(path, create=True):
    if create:
        path.mkdir(parents=True, mode=0o700, exist_ok=True)
    info = path.lstat()
    if path.is_symlink() or info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) & 0o077:
        raise ValueError('Use an owned private state directory')


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


class Sensor:
    def __init__(self, directory):
        self.root = Path(directory)
        private_directory(self.root)
        self.path = self.root / 'events.sqlite'
        if self.path.exists() or self.path.is_symlink():
            info = self.path.lstat()
            if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077 or info.st_nlink != 1:
                raise ValueError('Unsafe database refused')
        self.db = sqlite3.connect(self.path, timeout=5)
        self.path.chmod(0o600)
        self.db.execute('PRAGMA journal_mode=DELETE')
        self.db.execute('PRAGMA max_page_count=1024')
        self.db.executescript('''CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY,value TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS events (seq INTEGER PRIMARY KEY, at INTEGER NOT NULL, kind TEXT NOT NULL, subject TEXT NOT NULL, info TEXT NOT NULL);''')

        with self.db:
            if self.get('epoch') is None:
                self.put('epoch', str(uuid.uuid4()))

    def close(self):
        self.db.close()

    def get(self, key, default=None):
        row = self.db.execute('SELECT value FROM meta WHERE key=?', (key,)).fetchone()
        return json.loads(row[0]) if row else default

    def put(self, key, value):
        self.db.execute('INSERT OR REPLACE INTO meta VALUES (?,?)', (key, json.dumps(value)))

    def emit(self, kind, subject, info, at=None):
        if kind not in KINDS:
            raise ValueError('Unsupported observation')
        seq = self.get('next', 1)
        self.db.execute('DELETE FROM events WHERE seq <= ?', (seq - CAPACITY,))
        self.db.execute('INSERT INTO events VALUES (?,?,?,?,?)',
                        (seq, int(time.time() if at is None else at), kind, str(subject)[:96], str(info)[:120]))
        self.put('next', seq + 1)

    def changed(self, key, value, kind, subject):
        previous = self.get(key)
        if previous is not None and previous != value:
            self.emit(kind, subject, 'Configuração alterada; confira se houve uma mudança autorizada.')
        self.put(key, value)

    def files(self):
        coverage = {}
        for name in FILES:
            path = Path(name)
            try:
                info = path.lstat()
                if not stat.S_ISREG(info.st_mode) or info.st_size > 1024 * 1024:
                    raise ValueError('Unsupported file')
                value = [hashlib.sha256(path.read_bytes()).hexdigest(), info.st_uid, stat.S_IMODE(info.st_mode)]
                self.changed('file:' + name, value, 'file_changed', name)
                coverage[name] = 'available'
            except (OSError, ValueError):
                coverage[name] = 'unavailable'
        return coverage

    def administrators(self):
        try:
            users = Path('/etc/passwd').read_text().splitlines()
            root = sorted(line.split(':')[0] for line in users if len(line.split(':')) == 7 and line.split(':')[2] == '0')
            admins = {g: sorted(grp.getgrnam(g).gr_mem) for g in ['sudo', 'adm']}
            self.changed('admins', dict(root=root, groups=admins), 'admin_changed', 'administradores locais')
            return 'available'
        except (OSError, KeyError, ValueError):
            return 'unavailable'

    def listeners(self):
        try:
            raw, status = bounded(['ss', '-H', '-lnt'], limit=65536, lines=512)
            if status != 'available':
                return status
            values = sorted(set(line.decode(errors='replace').split()[3] for line in raw if len(line.split()) >= 4))
            previous = self.get('listeners')
            opened = sorted(set(values) - set(previous)) if previous is not None else []
            if previous is not None:
                for value in opened[:16]:
                    self.emit('listener_opened', value, 'Novo listener TCP observado; confirme exposição e necessidade.')
            self.put('listeners', values)
            return 'partial: more than 16 new listeners' if len(opened) > 16 else 'available'
        except (OSError, subprocess.SubprocessError):
            return 'unavailable'

    def journal(self, entries):
        """Trusted journal metadata plus allowlisted summaries, not arbitrary text."""
        recent = self.get('journal_recent', [])
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            cursor = entry.get('__CURSOR')
            if not isinstance(cursor, str) or len(cursor) > 512:
                continue
            self.put('cursor', cursor)
            cursor_hash = hashlib.sha256(cursor.encode()).hexdigest()
            if cursor_hash in recent:
                continue
            recent = (recent + [cursor_hash])[-512:]
            self.put('journal_recent', recent)
            message = entry.get('MESSAGE', '')
            if not isinstance(message, str):
                continue
            unit = entry.get('_SYSTEMD_UNIT', '')
            try:
                at = int(entry.get('__REALTIME_TIMESTAMP', '0')) // 1000000
            except (TypeError, ValueError):
                continue
            if abs(int(time.time()) - at) > 86400:
                continue
            if unit in ('ssh.service', 'sshd.service') and entry.get('_UID') == '0':
                match = re.search(r'Failed (?:password|publickey).* from ([^ ]+)', message[:2048])
                if match:
                    try:
                        address = str(ipaddress.ip_address(match[1]))
                    except ValueError:
                        continue
                    self.emit('auth_failure', address, 'Autenticação SSH recusada.', at)
            if entry.get('_UID') == '0' and entry.get('_COMM') == 'sudo' and 'session opened for user root' in message[:2048]:
                self.emit('privileged_session', 'sudo', 'Sessão administrativa iniciada; verifique a autorização.', at)
            if entry.get('_TRANSPORT') == 'kernel' and '[SG DROP]' in message[:2048]:
                self.emit('firewall_drop', 'nftables', 'Pacote recusado por regra com prefixo SG DROP.', at)

    def tick(self, entries=None, journal_status=None):
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            if self.get('next') is None:
                self.emit('sensor_started', 'sensor', 'Linha de referência criada; alterações anteriores não são inferidas.')
            if entries is None:
                entries, journal_status = read_journal(self.get('cursor'))
            self.journal(entries)
            coverage = dict(journal=journal_status or 'available', files=self.files(),
                            administrators=self.administrators(), listeners=self.listeners())
            self.put('coverage', coverage)
            self.put('collected_at', int(time.time()))
        return self.snapshot()

    def snapshot(self):
        rows = self.db.execute('SELECT seq,at,kind,subject,info FROM events ORDER BY seq').fetchall()
        result = dict(schema=1, epoch=self.get('epoch'), capacity=CAPACITY, collected_at=self.get('collected_at', 0),
                    next_seq=self.get('next', 1), coverage=self.get('coverage', {}),
                    events=[dict(zip(['seq','at','kind','subject','info'], row)) for row in rows])
        while len(json.dumps(result).encode()) > 22000 and result['events']:
            result['events'].pop(0)
        return result


def bounded(command, limit=1024 * 1024, lines=200):
    """Drain a bounded page and always reap the child. Never invoke a shell."""
    import selectors
    with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as process:
        selector = selectors.DefaultSelector()
        selector.register(process.stdout, selectors.EVENT_READ)
        data = b''
        deadline = time.monotonic() + 5
        complete = False
        try:
            while time.monotonic() < deadline:
                if not selector.select(max(0, deadline - time.monotonic())):
                    break
                chunk = os.read(process.stdout.fileno(), 8192)
                if not chunk:
                    complete = True
                    break
                data += chunk
                if len(data) > limit or data.count(b'\n') >= lines:
                    break
        finally:
            selector.close()
            if not complete:
                process.kill()
            process.wait(timeout=5)
        status = 'available' if complete and process.returncode == 0 else 'partial'
        if complete and process.returncode != 0:
            status = 'unavailable'
        return data[:limit].splitlines()[:lines], status


def read_journal(cursor):
    try:
        allowed = os.geteuid() == 0 or any(grp.getgrgid(g).gr_name in ['systemd-journal', 'adm'] for g in os.getgroups())
        if not allowed:
            return [], 'unavailable: journal permission required'
        argv = ['journalctl', '--system', '--output=json', '--no-pager', '--no-tail']
        raw, status = bounded(argv + (['--after-cursor', cursor] if cursor else ['--since=-10min']))
        if status == 'unavailable' and cursor:
            raw, status = bounded(argv + ['--since=-10min'])
            status = 'partial: cursor lost; last ten minutes only'
        entries = []
        for line in raw:
            try:
                value = json.loads(line)
                if isinstance(value, dict):
                    entries.append(value)
            except (ValueError, UnicodeError):
                status = 'partial: malformed journal record'
        return entries, status
    except (OSError, KeyError, subprocess.SubprocessError):
        return [], 'unavailable: journal read failed'


def snapshot(directory):
    """Read-only inventory: an audit never starts or repairs a sensor database."""
    root = Path(directory)
    path = root / 'events.sqlite'
    try:
        private_directory(root, create=False)
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077 or info.st_nlink != 1:
            raise ValueError('Unsafe database')
        sensor = object.__new__(Sensor)
        sensor.db = sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True, timeout=5)
        try:
            sensor.db.execute('PRAGMA query_only=ON')
            return sensor.snapshot()
        finally:
            sensor.close()
    except (OSError, ValueError, sqlite3.Error):
        return dict(schema=1, status='unavailable')
