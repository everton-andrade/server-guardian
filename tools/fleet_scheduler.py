"""Persistently schedule rotating audit samples on the customer's Controller."""
import argparse
import json
import sqlite3
import time
from pathlib import Path

from fleet_service import fleet_document
from fleet_groups import bind_group
from orchestrator import Journal


def tick(groups, journal_path, interval=3600, now=None):
    if interval < 1:
        raise ValueError("Interval must be positive")
    now = time.time() if now is None else now
    journal = Journal(journal_path)
    completed = []
    for path in groups:
        config = json.loads(path.read_text())
        group_id = bind_group(journal, path, config)
        with journal.connect() as db:
            db.execute("CREATE TABLE IF NOT EXISTS fleet_schedule (group_id TEXT PRIMARY KEY, next_due REAL NOT NULL)")
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT next_due FROM fleet_schedule WHERE group_id=?", (group_id,)).fetchone()
            if row and row[0] > now:
                continue
            db.execute("INSERT OR REPLACE INTO fleet_schedule VALUES (?,?)", (group_id, now+interval))
            db.commit()
        doc, ok = fleet_document(path, journal_path, "sample")
        completed.append(dict(group_id=group_id, run_id=doc["rounds"][-1]["run_id"], passed=ok))
    return completed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("groups", nargs="+", type=Path)
    parser.add_argument("--journal", required=True, type=Path)
    parser.add_argument("--interval", type=int, default=3600)
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    if args.interval < 1:
        parser.error("Interval must be positive")
    while True:
        print(json.dumps(tick(args.groups,args.journal,args.interval)),flush=True)
        if args.once:
            return
        time.sleep(min(args.interval,30))


if __name__ == "__main__":
    main()
