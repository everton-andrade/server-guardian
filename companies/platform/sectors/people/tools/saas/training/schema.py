"""Additive, versioned training tables in the existing private SaaS database."""
from ..models import SaaSError

SCHEMA = (
    'CREATE TABLE IF NOT EXISTS training_metadata(version INTEGER PRIMARY KEY CHECK(version=1))',
    '''CREATE TABLE IF NOT EXISTS training_people(id TEXT PRIMARY KEY,organization_id TEXT NOT NULL REFERENCES organizations(id),
       email TEXT NOT NULL,name TEXT NOT NULL,group_name TEXT NOT NULL,active INTEGER NOT NULL CHECK(active IN (0,1)),
       approved_by TEXT NOT NULL REFERENCES users(id),UNIQUE(organization_id,email))''',
    '''CREATE TABLE IF NOT EXISTS training_campaigns(id TEXT PRIMARY KEY,organization_id TEXT NOT NULL REFERENCES organizations(id),
       name TEXT NOT NULL,kind TEXT NOT NULL CHECK(kind IN ('document','response')),group_name TEXT NOT NULL,
       template TEXT NOT NULL,delivery_mode TEXT NOT NULL CHECK(delivery_mode IN ('local','smtp')),
       status TEXT NOT NULL CHECK(status IN ('draft','approved','paused','cancelled')),
       created REAL NOT NULL,starts REAL NOT NULL,window_days INTEGER NOT NULL,interval_days INTEGER NOT NULL,runs INTEGER NOT NULL,
       base_url TEXT NOT NULL,approval_hash TEXT,approved_by TEXT REFERENCES users(id),retention_days INTEGER NOT NULL DEFAULT 90,
       erased_jobs INTEGER NOT NULL DEFAULT 0)''',
    '''CREATE TABLE IF NOT EXISTS training_jobs(id TEXT PRIMARY KEY,campaign_id TEXT NOT NULL REFERENCES training_campaigns(id) ON DELETE CASCADE,
       person_id TEXT NOT NULL REFERENCES training_people(id) ON DELETE CASCADE,run INTEGER NOT NULL,due REAL NOT NULL,expires REAL NOT NULL,
       state TEXT NOT NULL CHECK(state IN ('queued','dispatching','accepted','failed','uncertain','skipped','cancelled')),
       token_hash TEXT NOT NULL UNIQUE,token_secret TEXT NOT NULL,attempts INTEGER NOT NULL DEFAULT 0,
       accepted REAL,error TEXT,transport TEXT,UNIQUE(campaign_id,person_id,run))''',
    '''CREATE TABLE IF NOT EXISTS training_events(job_id TEXT NOT NULL REFERENCES training_jobs(id) ON DELETE CASCADE,
       kind TEXT NOT NULL CHECK(kind IN ('visit_unclassified','interaction','reported','learned','quiz_attempt','acknowledged')),
       at REAL NOT NULL,PRIMARY KEY(job_id,kind))''',
    '''CREATE TABLE IF NOT EXISTS training_challenges(hash TEXT PRIMARY KEY,job_id TEXT NOT NULL REFERENCES training_jobs(id) ON DELETE CASCADE,
       expires REAL NOT NULL)''',
    'CREATE INDEX IF NOT EXISTS training_jobs_due ON training_jobs(state,due)',
    'CREATE INDEX IF NOT EXISTS training_people_scope ON training_people(organization_id,group_name)',
)


def initialize(store):
    with store.transaction() as db:
        if db.execute("SELECT 1 FROM sqlite_master WHERE name='training_metadata'").fetchone():
            if [r[0] for r in db.execute('SELECT version FROM training_metadata')] != [1]:
                raise SaaSError('unsupported_schema','Schema de treinamento incompatível; preserve o estado.')
        for statement in SCHEMA:
            db.execute(statement)
        db.execute('INSERT OR IGNORE INTO training_metadata VALUES (1)')
