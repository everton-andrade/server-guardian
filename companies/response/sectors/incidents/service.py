"""Case-bound, operator-initiated defensive triage."""
import json
import time
from datetime import datetime
from uuid import UUID, uuid4

from .store import Store, private


def text_field(value, limit):
    if not isinstance(value, str) or not value.strip() or len(value) > limit or not value.isprintable():
        raise ValueError('Campo vazio, inválido ou acima do limite.')
    return value.strip()


class Incidents:
    def __init__(self, directory, fleet):
        self.store = Store(directory)
        self.fleet = fleet

    def _members(self):
        # The OS owner manages the team file independently of client accounts.
        policy = self.store.directory / 'team.json'
        private(policy)
        with policy.open(encoding='utf-8') as handle:
            raw = handle.read(16385)
        if len(raw) > 16384:
            raise ValueError('Lista da equipe acima do limite.')
        members = json.loads(raw)
        if not isinstance(members, list) or any(
                not isinstance(member, str) or str(UUID(member)) != member for member in members):
            raise ValueError('A lista da equipe precisa conter IDs de usuários.')
        return members

    def _operator(self, token, organization, machine, agent=None):
        members = self._members()
        target = self.fleet.target(token, organization, machine)
        if target['operator'] not in members or (agent is not None and target['agent'] != agent):
            raise PermissionError('Operador ou identidade da máquina fora do escopo.')
        return target

    def dashboard_user(self, token):
        actor = self.fleet.user(token)
        if actor['id'] not in self._members() or actor['role'] not in ('platform_admin', 'admin', 'operator'):
            raise PermissionError('Acesso restrito à equipe.')
        return actor

    def dashboard(self, token):
        actor = self.dashboard_user(token)
        query = 'SELECT id FROM cases WHERE closed=0 AND expires>?'
        params = [time.time()]
        if actor['organization_id'] is not None:
            query += ' AND organization=?'
            params.append(actor['organization_id'])
        with self.store.transaction() as db:
            identifiers = [row['id'] for row in db.execute(query + ' ORDER BY organization,machine,id', params)]
        results = []
        for identifier in identifiers:
            try:
                results.append(self.alerts(token, identifier))
            except PermissionError:
                continue
        self.dashboard_user(token)
        return results

    def diagnosis(self, token, identifier):
        with self.store.transaction() as db:
            case = self._case(db, identifier)
            self._require_active(case)
            self._operator(token, case['organization'], case['machine'], case['agent'])
            result = self.fleet.details(token, case['organization'], case['machine'], case['agent'])
            self._require_active(case)
            return result

    @staticmethod
    def _case(db, identifier):
        row = db.execute('SELECT * FROM cases WHERE id=?', (identifier,)).fetchone()
        if row is None:
            raise PermissionError('Caso indisponível.')
        return dict(row)

    @staticmethod
    def _event(db, identifier, operator, action, detail):
        return db.execute(
            'INSERT INTO events(case_id,operator,at,action,detail) VALUES (?,?,?,?,?)',
            (identifier, operator, time.time(), action, json.dumps(detail, ensure_ascii=False)),
        ).lastrowid

    def open(self, token, organization, machine, ticket, summary, expires_at):
        expires = datetime.fromisoformat(expires_at)
        if expires.utcoffset() is None or expires.timestamp() <= time.time():
            raise ValueError('Informe uma data de expiração futura com fuso horário.')
        ticket = text_field(ticket, 200)
        summary = text_field(summary, 500)
        target = self._operator(token, organization, machine)
        identifier = str(uuid4())
        with self.store.transaction() as db:
            db.execute('INSERT INTO cases(id,organization,machine,agent,ticket,summary,expires) VALUES (?,?,?,?,?,?,?)',
                       (identifier, organization, machine, target['agent'], ticket, summary, expires.timestamp()))
            self._event(db, identifier, target['operator'], 'opened', {})
            return self._case(db, identifier)

    def show(self, token, identifier):
        with self.store.transaction() as db:
            case = self._case(db, identifier)
            self._operator(token, case['organization'], case['machine'], case['agent'])
            events = db.execute('SELECT * FROM events WHERE case_id=? ORDER BY id', (identifier,))
            return {**case, 'events': [{**row, 'detail': json.loads(row['detail'])} for row in events]}

    def note(self, token, identifier, phase, note):
        if phase not in ('triage', 'containment', 'recovery', 'close'):
            raise ValueError('Fase inválida.')
        note = text_field(note, 2000)
        with self.store.transaction() as db:
            case = self._case(db, identifier)
            actor = self._operator(token, case['organization'], case['machine'], case['agent'])
            if case['closed']:
                raise ValueError('Caso encerrado.')
            self._require_active(case)
            if phase == 'close':
                db.execute('UPDATE cases SET closed=1 WHERE id=?', (identifier,))
            self._event(db, identifier, actor['operator'], phase, {'note': note})
        return {'id': identifier, 'phase': phase}

    @staticmethod
    def _require_active(case):
        if case['closed'] or case['expires'] <= time.time():
            raise PermissionError('Caso encerrado ou autorização expirada.')

    def alerts(self, token, identifier):
        with self.store.transaction() as db:
            case = self._case(db, identifier)
            self._require_active(case)
            actor = self._operator(token, case['organization'], case['machine'], case['agent'])
            snapshot = self.fleet.observation(token, case['organization'], case['machine'], case['agent'])
            self._require_active(case)
            last = db.execute(
                "SELECT id,detail FROM events WHERE case_id=? AND action='alerts_changed' ORDER BY id DESC LIMIT 1",
                (identifier,),
            ).fetchone()
            previous = json.loads(last['detail'])['active'] if last else []
            active = set(snapshot.pop('issues'))
            if snapshot['health'] != 'verified':
                # Missing data cannot clear a diagnostic finding.
                active.update(code for code in previous if not code.startswith('collection:'))
                active.add('collection:' + snapshot['health'])
            active = sorted(active)
            event_id = last['id'] if last else None
            if active != previous:
                detail = dict(active=active, raised=sorted(set(active) - set(previous)),
                              cleared=sorted(set(previous) - set(active)), **snapshot)
                event_id = self._event(db, identifier, actor['operator'], 'alerts_changed', detail)
            return dict(case_id=identifier, organization_id=case['organization'],
                        machine_id=case['machine'], active=active, alert_event_id=event_id, **snapshot)

    def collect(self, token, identifier):
        with self.store.transaction() as db:
            case = self._case(db, identifier)
            actor = self._operator(token, case['organization'], case['machine'], case['agent'])
            self._require_active(case)
            attempt = str(uuid4())
            self._event(db, identifier, actor['operator'], 'collection_started', {'attempt': attempt})
        try:
            result = self.fleet.collect(token, case['organization'], case['machine'])
        except Exception:
            with self.store.transaction() as db:
                self._event(db, identifier, actor['operator'], 'collection_interrupted', {'attempt': attempt})
            raise
        detail = {'attempt': attempt, 'status': result['status']}
        if 'observation_id' in result:
            detail['observation_id'] = result['observation_id']
        with self.store.transaction() as db:
            self._event(db, identifier, actor['operator'], 'collection_finished', detail)
        return detail
