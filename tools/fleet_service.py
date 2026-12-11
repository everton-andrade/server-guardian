"""Group maintenance reports from verified Controller observations."""
from uuid import uuid4
from fleet_groups import bind_group
import json
import os
import socket
import sqlite3
import ssl
from pathlib import Path
from urllib.parse import urlparse
from urllib.error import URLError
from urllib.request import HTTPRedirectHandler, build_opener

from fleet_report import document
from orchestrator import Journal, run_targets, utc_now, validate_registry


class PreserveHTTPS(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if req.type == "https" and urlparse(newurl).scheme != "https":
            raise URLError("HTTPS check refused a redirect to an insecure transport")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def probe(spec):
    kind, target = spec["type"], spec["target"]
    if kind == "http_json":
        from application_probe import json_probe
        return json_probe(spec)
    if kind == "http" and urlparse(target).scheme in ("http", "https"):
        with build_opener(PreserveHTTPS()).open(target, timeout=5) as response:
            return 200 <= response.status < 300
    if kind == "dns":
        return bool(socket.getaddrinfo(target, None))
    if kind == "tls":
        with socket.create_connection((target, spec.get("port", 443)), timeout=5) as sock:
            with ssl.create_default_context().wrap_socket(sock, server_hostname=target):
                return True
    if kind == "sqlite":
        uri = Path(target).resolve().as_uri() + "?mode=ro"
        with sqlite3.connect(uri, uri=True) as db:
            db.execute("PRAGMA query_only=ON")
            return db.execute("PRAGMA quick_check(1)").fetchone() == ("ok",)
    raise ValueError("Invalid check type or URL")


def changes(previous, current):
    if previous is None:
        return None
    result = {}
    for name in sorted(set(previous) | set(current)):
        if name == "fleet":
            old = previous.get(name, {})
            for section, value in current.get(name, {}).items():
                prior = old.get(section, {})
                if value != prior:
                    if "items" in value and "items" in prior:
                        a, b = set(prior["items"]), set(value["items"])
                        result[section] = {"added": sorted(b-a), "removed": sorted(a-b)}
                    else:
                        result[section] = {"before": prior.get("sha256"), "after": value.get("sha256")}
        elif previous.get(name) != current.get(name):
            result[name] = {"before": previous.get(name), "after": current.get(name)}
    return result


def report(journal, targets, stale_hours, group_id=None):
    from datetime import datetime, timezone
    machines = []
    with journal.connect() as db:
        db.row_factory = sqlite3.Row
        for target in targets:
            scope = " AND run_id IN (SELECT run_id FROM fleet_checks WHERE group_id=?)" if group_id else ""
            rows = db.execute("""SELECT e.*, o.response FROM executions e LEFT JOIN observations o
                USING(run_id,target) WHERE server_id=?""" + scope + " ORDER BY created_at, e.rowid",
                              (target["server_id"], group_id) if group_id else (target["server_id"],))
            history, previous, last, version = [], None, None, None
            for row in rows:
                event = dict(time=row["updated_at"], status=row["status"], run_id=row["run_id"])
                if row["response"]:
                    response = json.loads(row["response"])
                    inventory = response["result"]["inventory"]
                    event["changes"] = changes(previous, inventory)
                    event["coverage"] = {k: v.get("status", "detailed" if "items" in v else "digest")
                                         for k, v in inventory.get("fleet", {}).items()}
                    previous, last, version = inventory, row["updated_at"], response.get("agent_version")
                history.append(event)
            recent = last and (datetime.now(timezone.utc) - datetime.fromisoformat(
                last.replace("Z", "+00:00"))).total_seconds() <= stale_hours * 3600
            fresh = bool(recent and history[-1]["status"] == "success")
            machines.append(dict(name=target["name"], server_id=target["server_id"], history=history,
                                 status="current" if fresh else "pending", last_verified_contact=last,
                                 last_verified_audit=last, agent_version=version))
    return machines


def fleet_document(path, journal_path, action="report", phase="routine", stale_hours=24):
    config = json.loads(path.read_text())
    registry = path.parent / config["registry"]
    targets = validate_registry(registry)
    journal = Journal(journal_path)
    group = config["name"]
    group_id = bind_group(journal, path, config)
    ok = True
    with journal.connect() as db:
        if action in ("collect", "retry", "sample"):
            selected = targets
            if action == "retry":
                pending = {m["server_id"] for m in report(journal, targets, stale_hours, group_id)
                           if m["status"] == "pending"}
                selected = [t for t in targets if t["server_id"] in pending]
            if action == "sample":
                size = config.get("sample_size", 1)
                if type(size) is not int or not 1 <= size <= len(targets):
                    raise ValueError("Invalid group sample size")
                db.execute("CREATE TABLE IF NOT EXISTS fleet_rotation (group_id TEXT PRIMARY KEY, cursor INTEGER NOT NULL)")
                db.execute("BEGIN IMMEDIATE")
                row = db.execute("SELECT cursor FROM fleet_rotation WHERE group_id=?", (group_id,)).fetchone()
                cursor = row[0] if row else 0
                selected = [targets[(cursor+i) % len(targets)] for i in range(size)]
                db.execute("INSERT OR REPLACE INTO fleet_rotation VALUES (?,?)", (group_id, cursor+size))
                db.commit()
            run_id = str(uuid4())
            db.execute("INSERT INTO fleet_checks(group_name,group_id,run_id,phase,time,results) VALUES (?,?,?,?,?,?)",
                       (group, group_id, run_id, phase, utc_now(), "[]"))
            db.commit()
            os.environ["SG_FLEET_INVENTORY"] = "1"
            batch = run_targets(selected, journal, 2, run_id)
            ok = all(row["status"] == "success" for row in batch["results"])
            from security_events import EventStore
            store = EventStore(Path(journal_path).parent / 'security-events.sqlite')
            for target in selected:
                row = db.execute('SELECT response FROM observations WHERE run_id=? AND target=?', (run_id, target['name'])).fetchone()
                if row:
                    inventory = json.loads(row[0])['result']['inventory']
                    batch_events = inventory.get('security_events', {'schema': 1, 'status': 'unavailable'})
                    try:
                        store.ingest(target['server_id'], target['name'], batch_events)
                    except ValueError:
                        pass  # Isolate malformed optional telemetry from the verified base audit.
                else:
                    store.failure(target['server_id'], target['name'])
            results = []
            for spec in config.get("checks", []):
                try:
                    passed = probe(spec)
                except (OSError, ValueError, sqlite3.Error):
                    passed = False
                results.append(dict(name=spec["name"], passed=passed))
                ok = ok and passed
            db.execute("UPDATE fleet_checks SET results=? WHERE group_id=? AND run_id=?",
                       (json.dumps(results), group_id, run_id))
        rounds = [dict(run_id=r, phase=p, time=t, checks=json.loads(c)) for r,p,t,c in
                  db.execute("SELECT run_id,phase,time,results FROM fleet_checks WHERE group_id=? ORDER BY rowid", (group_id,))]
    recoveries = []
    from sg_hardlinks import verify_receipt
    from sg00.identity import read_public
    for entry in config.get("recoveries", []):
        target = next((t for t in targets if t["name"] == entry["machine"]), None)
        if target is None:
            raise ValueError("Recovery target outside group")
        pin = json.loads((path.parent / entry["broker_pin"]).read_text())
        controller = read_public(target["controller_state"] / "identity.json", "controller")
        signed = json.loads((path.parent / entry["receipt"]).read_text())
        result = verify_receipt(signed, pin, controller)
        if signed["request"]["operation"] != "rollback":
            raise ValueError("Expected rollback receipt")
        recoveries.append(dict(machine=target["name"], broker_id=pin["server_id"],
                               transaction=signed["request"]["execution_id"], result=result, signed_receipt=signed))
    doc = document(group, report(journal, targets, stale_hours, group_id), rounds, recoveries,
                   [c["name"] for c in config.get("checks", [])], group_id)
    from control_catalog import Catalog
    from control_plans import batches
    doc["catalog"] = [c.declaration for c in Catalog().controls]
    with journal.connect() as db:
        doc["hardening_runs"] = batches(db, group_id)
    return doc, ok
