"""Stable Controller groups and transactional migration of legacy rounds."""
from uuid import NAMESPACE_URL, uuid4, uuid5


def legacy_id(name):
    return str(uuid5(NAMESPACE_URL, "server-guardian/group/" + name))


def bind_group(journal, path, config):
    with journal.connect() as db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("CREATE TABLE IF NOT EXISTS fleet_checks (group_name TEXT, run_id TEXT, phase TEXT, time TEXT, results TEXT)")
        db.execute("CREATE TABLE IF NOT EXISTS fleet_groups (path TEXT PRIMARY KEY, id TEXT NOT NULL UNIQUE)")
        columns = {row[1] for row in db.execute("PRAGMA table_info(fleet_checks)")}
        if "group_id" not in columns:
            db.execute("ALTER TABLE fleet_checks ADD COLUMN group_id TEXT")
            for (name,) in db.execute("SELECT DISTINCT group_name FROM fleet_checks").fetchall():
                db.execute("UPDATE fleet_checks SET group_id=? WHERE group_name=?", (legacy_id(name), name))
        key = str(path.resolve())
        row = db.execute("SELECT id FROM fleet_groups WHERE path=?", (key,)).fetchone()
        explicit = config.get("group_id")
        if row:
            if explicit and explicit != row[0]:
                raise ValueError("O arquivo já pertence a outro ID de grupo")
            return row[0]
        candidate = explicit or legacy_id(config["name"])
        if db.execute("SELECT 1 FROM fleet_groups WHERE id=?", (candidate,)).fetchone():
            if explicit:
                raise ValueError("ID já associado a outro arquivo de grupo")
            candidate = str(uuid4())
        db.execute("INSERT INTO fleet_groups VALUES (?,?)", (key, candidate))
        return candidate
