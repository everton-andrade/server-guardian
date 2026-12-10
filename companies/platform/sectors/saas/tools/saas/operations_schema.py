"""Additive operations schema, kept separate from the account contract."""
SCHEMA = (
    'CREATE TABLE IF NOT EXISTS operations_metadata(version INTEGER PRIMARY KEY CHECK(version=1))',
    '''CREATE TABLE IF NOT EXISTS machine_invites(hash TEXT PRIMARY KEY,organization_id TEXT NOT NULL REFERENCES organizations(id),
       name TEXT NOT NULL,connection TEXT NOT NULL,expires REAL NOT NULL,used INTEGER NOT NULL DEFAULT 0 CHECK(used IN (0,1)))''',
    '''CREATE TABLE IF NOT EXISTS machines(id TEXT PRIMARY KEY,organization_id TEXT NOT NULL REFERENCES organizations(id),
       agent_id TEXT NOT NULL UNIQUE,name TEXT NOT NULL,group_name TEXT NOT NULL,connection TEXT NOT NULL,
       created REAL NOT NULL,baseline TEXT,last_verified REAL,last_attempt REAL,last_error TEXT,
       UNIQUE(organization_id,name))''',
    '''CREATE TABLE IF NOT EXISTS machine_observations(id INTEGER PRIMARY KEY,machine_id TEXT NOT NULL REFERENCES machines(id),
       request_id TEXT NOT NULL UNIQUE,at REAL NOT NULL,inventory TEXT NOT NULL,response TEXT NOT NULL,drift TEXT NOT NULL)''',
    '''CREATE TABLE IF NOT EXISTS machine_diagnostic_policy_history(id INTEGER PRIMARY KEY,machine_id TEXT NOT NULL REFERENCES machines(id),body TEXT NOT NULL,actor TEXT NOT NULL,at REAL NOT NULL)''',
    '''CREATE TABLE IF NOT EXISTS machine_diagnostic_policies(machine_id TEXT PRIMARY KEY REFERENCES machines(id),body TEXT NOT NULL,revision INTEGER NOT NULL REFERENCES machine_diagnostic_policy_history(id),updated REAL NOT NULL)''',
    '''CREATE TABLE IF NOT EXISTS machine_access_checks(id TEXT PRIMARY KEY,machine_id TEXT NOT NULL REFERENCES machines(id),at REAL NOT NULL,request_id TEXT NOT NULL UNIQUE,response TEXT NOT NULL)''',
    'CREATE INDEX IF NOT EXISTS machine_observations_scope ON machine_observations(machine_id,at)',
    '''CREATE TABLE IF NOT EXISTS machine_operations(id TEXT PRIMARY KEY,organization_id TEXT NOT NULL REFERENCES organizations(id),
       control TEXT NOT NULL,machines TEXT NOT NULL,status TEXT NOT NULL,created REAL NOT NULL,updated REAL NOT NULL,
       approval TEXT,result TEXT NOT NULL DEFAULT '{}')''',
    '''CREATE TABLE IF NOT EXISTS machine_schedules(organization_id TEXT PRIMARY KEY REFERENCES organizations(id),
       interval_seconds INTEGER NOT NULL,last_started REAL)''',
)


def initialize(store):
    with store.transaction() as db:
        tables={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if 'operations_metadata' in tables and [r[0] for r in db.execute('SELECT version FROM operations_metadata')]!=[1]:
            from .models import SaaSError
            raise SaaSError('unsupported_schema','Schema de operações incompatível; preserve o banco.')
        for statement in SCHEMA:db.execute(statement)
        db.execute('INSERT OR IGNORE INTO operations_metadata VALUES (1)')
