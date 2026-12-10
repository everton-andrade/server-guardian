"""Platform v1 port: existing authentication and authorization stay authoritative."""
CONTRACT='sg.company.platform.v1'


def accounts(state,**options):
    from tools.saas import SaaS
    return SaaS(state,**options)


def training(service):
    from tools.saas.training import Training
    return Training(service)


def controls():
    from control_catalog import Catalog
    return Catalog()


class IncidentFleet:
    """Tenant-scoped access to enrolled machines through the existing diagnostics."""

    def __init__(self, service):
        from tools.saas.machines import Machines
        self.machines = Machines(service)
        self.service = service

    def target(self, token, organization, machine):
        from tools.saas.models import SaaSError
        try:
            with self.service._operation(token, 'incident_target') as (db, actor):
                row = self.machines.row(db, actor, organization, machine, write=True)
                return {'operator': actor.id, 'agent': row['agent_id']}
        except SaaSError as exc:
            raise PermissionError('Sessão ou máquina sem autorização operacional.') from exc

    def login(self, name, password, organization):
        from tools.saas.models import SaaSError
        try:
            token = self.service.auth.login(name, password, organization)
            if not token:
                raise PermissionError("Credenciais inválidas.")
            return token
        except SaaSError as exc:
            raise PermissionError('Credenciais inválidas.') from exc

    def logout(self, token):
        from tools.saas.models import SaaSError
        try:
            self.service.auth.logout(token)
        except SaaSError:
            pass

    def user(self, token):
        from tools.saas.models import SaaSError
        try:
            return self.service.whoami(token)
        except SaaSError as exc:
            raise PermissionError('Sessão inválida.') from exc

    def enrolled(self, token):
        from tools.saas.models import SaaSError, denied
        try:
            with self.service._operation(token, 'incident_directory') as (db, actor):
                if actor.role not in ('platform_admin', 'operator', 'admin'):
                    raise denied()
                rows = db.execute("""SELECT m.id, m.organization_id, m.name, o.name AS client
                    FROM machines m JOIN organizations o ON m.organization_id=o.id
                    WHERE o.active=1 AND (?='platform_admin' OR m.organization_id=?)
                    ORDER BY o.name,m.name,m.id""", (actor.role, actor.organization_id))
                return [dict(row) for row in rows]
        except SaaSError as exc:
            raise PermissionError('Diretório indisponível.') from exc

    def details(self, token, organization, machine, expected_agent):
        from tools.saas.models import SaaSError, denied
        try:
            with self.service._operation(token, 'incident_diagnosis') as (db, actor):
                row = self.machines.row(db, actor, organization, machine, write=True)
                if row['agent_id'] != expected_agent:
                    raise denied()
                public = self.machines.public(db, row)
                return {key: public[key] for key in ('name', 'observation_id', 'last_verified', 'diagnostics')}
        except SaaSError as exc:
            raise PermissionError('Diagnóstico indisponível.') from exc

    def observation(self, token, organization, machine, expected_agent):
        """Return alert indicators and observation references, without raw inventory."""
        from tools.saas.models import SaaSError, denied
        try:
            with self.service._operation(token, 'incident_observation') as (db, actor):
                row = self.machines.row(db, actor, organization, machine, write=True)
                if row['agent_id'] != expected_agent:
                    raise denied()
                public = self.machines.public(db, row)
                schedule = db.execute(
                    'SELECT interval_seconds FROM machine_schedules WHERE organization_id=?',
                    (organization,),
                ).fetchone()
                deadline = 2 * schedule['interval_seconds'] if schedule else 3600
                verified = row['last_verified']
                if row['last_error']:
                    health = 'unavailable'
                elif verified is None or self.service.auth.clock() - verified >= deadline:
                    health = 'stale'
                else:
                    health = 'verified'
                issues = set(public['issues']) - {'attention', 'stale', 'unavailable'}
                issues.update('baseline_changed:' + field for field in public['changes'])
                return dict(
                    machine_name=row['name'], organization_name=self.service._organization(db, actor, organization)['name'],
                    health=health, observation_id=public['observation_id'],
                    last_verified=verified, last_attempt=row['last_attempt'],
                    stale_after_seconds=deadline, issues=sorted(issues),
                )
        except SaaSError as exc:
            raise PermissionError('Observação sem autorização operacional.') from exc

    def collect(self, token, organization, machine):
        from tools.saas.models import SaaSError
        try:
            return self.machines.collect(token, organization, machine)
        except SaaSError as exc:
            raise PermissionError('Coleta recusada pela Platform.') from exc


def incident_session(path):
    from tools.saas.cli import read_session
    from tools.saas.models import SaaSError
    try:
        return read_session(path.absolute())
    except SaaSError as exc:
        raise PermissionError('Arquivo de sessão da Platform inválido.') from exc


def host_diagnostics(policy=None,ssh_context=None):
    """Read-only diagnostics port; existing policy/SSH validators stay authoritative."""
    from tools.saas.local_diagnostics import document
    if policy is not None:
        from tools.saas.diagnostic_policy import validate
        policy=validate(policy)
    if ssh_context is not None:
        from sg00.access_diagnostics import validate_context
        ssh_context=validate_context(ssh_context)
    return document(policy,ssh_context)
