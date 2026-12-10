"""Organization administration with authorization inside each database transaction."""
import secrets
import sqlite3
import time
from contextlib import contextmanager
from dataclasses import asdict
from uuid import uuid4

from tools.controller_auth import password_hash
from .authentication import Authentication, public_user
from .models import ROLES, SaaSError, cursor, denied, organization_name, password, username
from .storage import Store


class SaaS:
    def __init__(self, state, clock=time.time, session_ttl=1800):
        self.store = Store(state)
        self.auth = Authentication(self.store, clock, session_ttl)

    def bootstrap(self, name, secret):
        name, secret = username(name), password(secret)
        salt = secrets.token_bytes(16)
        hashed = password_hash(secret, salt)
        with self.store.transaction() as db:
            if db.execute('SELECT 1 FROM users LIMIT 1').fetchone():
                raise SaaSError('already_initialized', 'A plataforma já foi inicializada; use login ou recuperação local.')
            identifier = str(uuid4())
            db.execute("INSERT INTO users VALUES (?,?,?,NULL,'platform_admin',1,?,?)", (identifier, 'platform', name, salt, hashed))
            self.auth.audit(db, identifier, None, 'platform_initialized', identifier)
            return dict(id=identifier, name=name, role='platform_admin', organization_id=None)

    @contextmanager
    def _operation(self, token, action):
        actor = None
        try:
            with self.store.transaction() as db:
                actor = self.auth.principal(db, token)
                yield db, actor
        except (SaaSError, sqlite3.IntegrityError) as exc:
            with self.store.transaction() as db:
                self.auth.audit(db, actor.id if actor else None, actor.organization_id if actor else None, action, '', 'denied')
            if isinstance(exc, sqlite3.IntegrityError):
                raise SaaSError('conflict', 'Nome indisponível ou cadastro incompatível; nenhum registro parcial foi salvo.') from None
            raise

    def whoami(self, token):
        with self._operation(token, 'whoami') as (db, actor):
            return asdict(actor)

    def _platform(self, actor):
        if actor.role != 'platform_admin':
            raise denied()

    def _admin(self, actor):
        if actor.role not in ('platform_admin', 'admin'):
            raise denied()

    def _organization(self, db, actor, identifier):
        if not isinstance(identifier, str) or not 1 <= len(identifier) <= 64 or not identifier.isascii():
            raise denied()
        if actor.role != 'platform_admin' and identifier != actor.organization_id:
            raise denied()
        row = db.execute('SELECT id,name,active FROM organizations WHERE id=?', (identifier,)).fetchone()
        if row is None:
            raise denied()
        return dict(id=row['id'], name=row['name'], active=bool(row['active']))

    def create_organization(self, token, name):
        name = organization_name(name)
        with self._operation(token, 'organization_create') as (db, actor):
            self._platform(actor)
            identifier = str(uuid4())
            db.execute('INSERT INTO organizations VALUES (?,?,?,1)', (identifier, name, name.casefold()))
            self.auth.audit(db, actor.id, identifier, 'organization_created', identifier)
            return self._organization(db, actor, identifier)

    def organization(self, token, identifier):
        with self._operation(token, 'organization_read') as (db, actor):
            return self._organization(db, actor, identifier)

    def organizations(self, token, after=''):
        after = cursor(after, 120)
        with self._operation(token, 'organizations_list') as (db, actor):
            if actor.role != 'platform_admin':
                return dict(items=[self._organization(db, actor, actor.organization_id)], next_after=None)
            rows = [dict(id=r['id'],name=r['name'],active=bool(r['active'])) for r in db.execute('SELECT id,name,active FROM organizations WHERE name_key>? ORDER BY name_key LIMIT 101', (after.casefold(),))]
            return self._page(rows)

    @staticmethod
    def _page(rows):
        return dict(items=rows[:100], next_after=rows[99]['name'].casefold() if len(rows) > 100 else None)

    def set_organization_active(self, token, identifier, active):
        if type(active) is not bool:
            raise SaaSError('invalid_input', 'O estado precisa ser booleano.')
        with self._operation(token, 'organization_state') as (db, actor):
            self._platform(actor)
            self._organization(db, actor, identifier)
            db.execute('UPDATE organizations SET active=? WHERE id=?', (int(active), identifier))
            if not active:
                db.execute('DELETE FROM sessions WHERE user_id IN (SELECT id FROM users WHERE organization_id=?)', (identifier,))
            self.auth.audit(db, actor.id, identifier, 'organization_activated' if active else 'organization_suspended', identifier)
            return self._organization(db, actor, identifier)

    def create_user(self, token, organization_id, name, role, secret):
        name, secret = username(name), password(secret)
        if role not in ROLES:
            raise SaaSError('invalid_input', 'Papel inválido; use admin, operator ou reader.')
        with self._operation(token, 'user_create') as (db, actor):
            self._admin(actor)
            self._organization(db, actor, organization_id)
            if role != 'admin' and not db.execute("SELECT 1 FROM users WHERE organization_id=? AND role='admin' AND active=1", (organization_id,)).fetchone():
                raise SaaSError('admin_required', 'Cadastre primeiro um administrador da organização.')
            salt = secrets.token_bytes(16)
            hashed = password_hash(secret, salt)
            identifier = str(uuid4())
            db.execute('INSERT INTO users VALUES (?,?,?,?,?,1,?,?)', (identifier, organization_id, name, organization_id, role, salt, hashed))
            self.auth.audit(db, actor.id, organization_id, 'user_created', identifier)
            return self._user(db, organization_id, identifier)

    def _user(self, db, organization_id, identifier):
        if not isinstance(identifier, str) or not 1 <= len(identifier) <= 64 or not identifier.isascii():
            raise denied()
        row = db.execute('SELECT id,name,role,organization_id,active FROM users WHERE id=? AND organization_id=?', (identifier, organization_id)).fetchone()
        if row is None:
            raise denied()
        return public_user(row)

    def users(self, token, organization_id, after=''):
        after = cursor(after, 64)
        with self._operation(token, 'users_list') as (db, actor):
            self._admin(actor)
            self._organization(db, actor, organization_id)
            rows = [public_user(r) for r in db.execute('SELECT id,name,role,organization_id,active FROM users WHERE organization_id=? AND name>? ORDER BY name LIMIT 101', (organization_id, after.lower()))]
            return self._page(rows)

    def _mutable_user(self, db, actor, organization_id, identifier):
        self._admin(actor)
        self._organization(db, actor, organization_id)
        target = self._user(db, organization_id, identifier)
        if identifier == actor.id:
            raise SaaSError('self_change_forbidden', 'Use outro administrador para alterar o próprio acesso.')
        return target

    def _retain_admin(self, db, target):
        if target['role'] == 'admin' and target['active']:
            count = db.execute("SELECT count(*) FROM users WHERE organization_id=? AND active=1 AND role='admin'", (target['organization_id'],)).fetchone()[0]
            if count <= 1:
                raise SaaSError('last_admin', 'Mantenha ao menos um administrador ativo na organização.')

    def set_user_active(self, token, organization_id, identifier, active):
        if type(active) is not bool:
            raise SaaSError('invalid_input', 'O estado precisa ser booleano.')
        with self._operation(token, 'user_state') as (db, actor):
            target = self._mutable_user(db, actor, organization_id, identifier)
            if not active:
                self._retain_admin(db, target)
            db.execute('UPDATE users SET active=? WHERE id=? AND organization_id=?', (int(active), identifier, organization_id))
            db.execute('DELETE FROM sessions WHERE user_id=?', (identifier,))
            self.auth.audit(db, actor.id, organization_id, 'user_activated' if active else 'user_disabled', identifier)
            return self._user(db, organization_id, identifier)

    def set_role(self, token, organization_id, identifier, role):
        if role not in ROLES:
            raise SaaSError('invalid_input', 'Papel inválido.')
        with self._operation(token, 'user_role') as (db, actor):
            target = self._mutable_user(db, actor, organization_id, identifier)
            if target['role'] != role:
                self._retain_admin(db, target)
                db.execute('UPDATE users SET role=? WHERE id=? AND organization_id=?', (role, identifier, organization_id))
                db.execute('DELETE FROM sessions WHERE user_id=?', (identifier,))
            self.auth.audit(db, actor.id, organization_id, 'user_role_changed', identifier)
            return self._user(db, organization_id, identifier)

    def reset_password(self, token, organization_id, identifier, secret):
        secret = password(secret)
        with self._operation(token, 'user_password_reset') as (db, actor):
            self._mutable_user(db, actor, organization_id, identifier)
            salt = secrets.token_bytes(16)
            hashed = password_hash(secret, salt)
            db.execute('UPDATE users SET salt=?,password=? WHERE id=? AND organization_id=?', (salt, hashed, identifier, organization_id))
            db.execute('DELETE FROM sessions WHERE user_id=?', (identifier,))
            db.execute('DELETE FROM failures WHERE scope=? AND name=(SELECT name FROM users WHERE id=?)', (organization_id, identifier))
            self.auth.audit(db, actor.id, organization_id, 'user_password_reset', identifier)
            return dict(id=identifier, sessions_revoked=True)

    def recover_platform(self, name, secret):
        """Offline OS-owner recovery; must never be exposed as an unauthenticated API."""
        name, secret = username(name), password(secret)
        salt = secrets.token_bytes(16)
        hashed = password_hash(secret, salt)
        with self.store.transaction() as db:
            target = db.execute("SELECT id FROM users WHERE scope='platform' AND name=? AND role='platform_admin'", (name,)).fetchone()
            if target is None:
                raise denied()
            db.execute('UPDATE users SET salt=?,password=?,active=1 WHERE id=?', (salt, hashed, target['id']))
            db.execute('DELETE FROM sessions')
            db.execute("DELETE FROM failures WHERE (scope='platform' AND name=?) OR scope='*'", (name,))
            self.auth.audit(db, None, None, 'local_platform_recovery', target['id'])
            return dict(id=target['id'], sessions_revoked=True, scope='all_sessions')

    def events(self, token, organization_id=None, after=0):
        if type(after) is not int or after < 0:
            raise SaaSError('invalid_input', 'Cursor inválido.')
        with self._operation(token, 'audit_read') as (db, actor):
            self._admin(actor)
            if actor.role != 'platform_admin':
                organization_id = actor.organization_id if organization_id is None else organization_id
            if organization_id is not None:
                self._organization(db, actor, organization_id)
                rows = db.execute('SELECT * FROM audit WHERE organization_id=? AND id>? ORDER BY id LIMIT 101', (organization_id, after)).fetchall()
            else:
                rows = db.execute('SELECT * FROM audit WHERE id>? ORDER BY id LIMIT 101', (after,)).fetchall()
            return dict(items=[dict(r) for r in rows[:100]], next_after=rows[99]['id'] if len(rows) > 100 else None)
