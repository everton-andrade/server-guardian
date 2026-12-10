"""Sessions and login throttling, using the existing Controller password KDF."""
import hashlib
import hmac
import secrets

from tools.controller_auth import password_hash
from .models import Principal, authentication_failed, username

USER_COLUMNS = 'id,name,role,organization_id,active'


def public_user(row):
    return dict(id=row['id'], name=row['name'], role=row['role'], organization_id=row['organization_id'], active=bool(row['active']))


def token_hash(token):
    if not isinstance(token, str) or not 1 <= len(token) <= 128:
        raise authentication_failed()
    return hashlib.sha256(token.encode()).hexdigest()


class Authentication:
    def __init__(self, store, clock, ttl):
        if not 1 <= ttl <= 86400:
            raise ValueError('Duração de sessão inválida')
        self.store, self.clock, self.ttl = store, clock, ttl

    def principal(self, db, token):
        row = db.execute('''SELECT u.id,u.name,u.role,u.organization_id,u.active FROM sessions s
            JOIN users u ON u.id=s.user_id LEFT JOIN organizations o ON o.id=u.organization_id
            WHERE s.hash=? AND s.expires>? AND u.active=1
            AND (u.organization_id IS NULL OR o.active=1)''', (token_hash(token), self.clock())).fetchone()
        if row is None:
            raise authentication_failed()
        return Principal(row['id'], row['name'], row['role'], row['organization_id'])

    def audit(self, db, actor, organization, action, target, outcome='success'):
        db.execute('INSERT INTO audit(at,actor_id,organization_id,action,target,outcome) VALUES (?,?,?,?,?,?)',
                   (self.clock(), actor, organization, action, target, outcome))

    def _locked(self, db, scope, name, now):
        row = db.execute('SELECT locked_until FROM failures WHERE scope=? AND name=?', (scope, name)).fetchone()
        return row is not None and row[0] > now

    def _failure(self, db, scope, name, now, maximum):
        row = db.execute('SELECT attempts,started FROM failures WHERE scope=? AND name=?', (scope, name)).fetchone()
        attempts, started = (row['attempts']+1, row['started']) if row and row['started'] > now-300 else (1, now)
        db.execute('INSERT OR REPLACE INTO failures VALUES (?,?,?,?,?)',
                   (scope, name, attempts, started, now+300 if attempts >= maximum else 0))

    def login(self, name, password, organization_id=None):
        name = username(name)
        if not isinstance(password, str) or len(password) > 1024:
            raise authentication_failed()
        try:
            password.encode('utf-8')
        except UnicodeError:
            raise authentication_failed() from None
        scope = organization_id if organization_id is not None else 'platform'
        if not isinstance(scope, str) or not 1 <= len(scope) <= 64 or not scope.isascii():
            raise authentication_failed()
        now = self.clock()
        with self.store.transaction() as db:
            db.execute('DELETE FROM failures WHERE started<=?', (now-600,))
            row = db.execute('''SELECT u.*,o.active AS organization_active FROM users u
                LEFT JOIN organizations o ON o.id=u.organization_id WHERE u.scope=? AND u.name=?''', (scope, name)).fetchone()
            locked = self._locked(db, scope, name, now) or self._locked(db, '*', '*', now)
            salt, expected = (row['salt'], row['password']) if row else (bytes(16), bytes(32))
            matches = hmac.compare_digest(password_hash(password, salt), expected)
            valid = row is not None and row['active'] and (row['organization_id'] is None or row['organization_active'])
            if locked or not matches or not valid:
                if not locked:
                    self._failure(db, scope, name, now, 5)
                    self._failure(db, '*', '*', now, 50)
                self.audit(db, None, row['organization_id'] if row else None, 'login', row['id'] if row else '', 'denied')
                return None
            db.execute('DELETE FROM failures WHERE scope=? AND name=?', (scope, name))
            db.execute('DELETE FROM failures WHERE started<=?', (now-600,))
            db.execute('DELETE FROM sessions WHERE expires<=?', (now,))
            token = secrets.token_urlsafe(32)
            db.execute('INSERT INTO sessions VALUES (?,?,?,?)', (token_hash(token), row['id'], now, now+self.ttl))
            self.audit(db, row['id'], row['organization_id'], 'login', row['id'])
            return token

    def logout(self, token):
        with self.store.transaction() as db:
            row = db.execute('SELECT u.id,u.organization_id FROM sessions s JOIN users u ON u.id=s.user_id WHERE s.hash=?', (token_hash(token),)).fetchone()
            db.execute('DELETE FROM sessions WHERE hash=?', (token_hash(token),))
            if row:
                self.audit(db, row['id'], row['organization_id'], 'logout', row['id'])
