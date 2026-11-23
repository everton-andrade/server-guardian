"""Controller-approved pilot batches and reconciliation of signed control receipts."""

import fcntl
import json
import os
import sqlite3
from pathlib import Path
from uuid import uuid4

from control_catalog import Catalog, digest, load
from control_broker import verify_receipt
from controls_cli import remote
from fleet_groups import bind_group
from fleet_service import probe
from orchestrator import Journal, validate_registry, utc_now
from p2_signed_policy import Denied
from sg00.controller import exchange
from sg00.identity import read_public, write_new


def store(journal):
    db = sqlite3.connect(journal, timeout=20)
    db.row_factory = sqlite3.Row
    db.execute(
        """CREATE TABLE IF NOT EXISTS control_batches
        (id TEXT PRIMARY KEY, group_id TEXT NOT NULL, plan TEXT NOT NULL, status TEXT NOT NULL,
         actor TEXT NOT NULL, time TEXT NOT NULL)"""
    )
    db.execute(
        """CREATE TABLE IF NOT EXISTS control_steps
        (batch TEXT NOT NULL, target TEXT NOT NULL, status TEXT NOT NULL, detail TEXT NOT NULL,
         PRIMARY KEY(batch,target))"""
    )
    db.commit()
    return db


def configured(group_path, journal_path):
    config = json.loads(group_path.read_text())
    targets = validate_registry(group_path.parent / config["registry"])
    group_id = bind_group(Journal(journal_path), group_path, config)
    return config, targets, group_id


def connection(config, group_path, target):
    entry = config.get("hardening", {}).get(target["name"])
    if not isinstance(entry, dict):
        raise Denied("Configure hardening broker pin for " + target["name"])
    pin = json.loads((group_path.parent / entry["broker_pin"]).read_text())
    state = Path(entry.get("controller_state", target["controller_state"]))
    if not state.is_absolute():
        state = group_path.parent / state
    operational = dict(target)
    for field in ("ssh_config", "known_hosts"):
        if field in entry:
            path = group_path.parent / entry[field]
            if not path.is_file():
                raise Denied("Missing operational SSH configuration")
            operational[field] = path.resolve()
    return pin, state, operational


def health(config, target):
    results = []
    for spec in config.get("checks", []):
        try:
            passed = bool(probe(spec))
        except Exception:
            passed = False
        results.append(dict(name=spec["name"], passed=passed))
    try:
        public = read_public(target["agent_public"], "agent")
        reply = exchange(
            target["ssh_config"],
            target["known_hosts"],
            target["controller_state"],
            public,
        )
        available = (
            reply["status"] == "success" and reply["server_id"] == target["server_id"]
        )
    except Exception:
        available = False
    agent_check = dict(name="Agent autenticado", passed=available)
    if available:
        agent_check["signed_response"] = reply
        agent_check["agent_public"] = public
    results.append(agent_check)
    return results


def commercial(config, group_path, control, pin):
    if "free" in control.declaration["editions"]:
        return "free"
    from control_entitlement import evaluate

    data = json.loads((group_path.parent / config["commercial"]).read_text())
    assigned = data["assigned_servers"]
    result = evaluate(data, pin["server_id"], assigned)
    if pin["server_id"] not in assigned or not result.commercially_eligible:
        raise Denied("No eligible commercial seat")
    return result.edition


def conforming(control, result):
    if result["value_after"] != control.desired:
        return False
    if control.declaration["scope"] == "runtime":
        return True
    persistence = result.get("persistence", {})
    return bool(persistence.get("file_matches") and persistence.get("owner_id"))


def create_plan(group_path, journal_path, control_id, output):
    config, targets, group_id = configured(group_path, journal_path)
    control = Catalog().lookup(control_id)
    entries = []
    for target in targets:
        pin, state, operational = connection(config, group_path, target)
        tx = str(uuid4())
        initial = remote(
            operational, state, pin, control, tx, "status", "0" * 64, "any"
        )
        if not initial["result"]["applicable"]:
            raise Denied("Unsupported platform: " + target["name"])
        edition = commercial(config, group_path, control, pin)
        entries.append(
            dict(
                name=target["name"],
                transaction_id=tx,
                broker_id=pin["server_id"],
                initial=initial,
                edition=edition,
                decision=(
                    "observe" if conforming(control, initial["result"]) else "apply"
                ),
            )
        )
    plan = dict(
        schema="sg.control-plan.v1",
        id=str(uuid4()),
        group_id=group_id,
        group=config["name"],
        created_at=utc_now(),
        control=control.declaration,
        configuration_hash=digest(config),
        approved_checks_hash=digest(config.get("checks", [])),
        registry_hash=digest(
            json.loads((group_path.parent / config["registry"]).read_text())
        ),
        pilot=entries[0]["name"],
        targets=entries,
    )
    plan["plan_hash"] = digest(plan)
    output.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    write_new(output, json.dumps(plan, ensure_ascii=False, indent=2).encode())
    return plan


def validate_plan(plan, config, targets, group_id, group_path):
    unsigned = {k: v for k, v in plan.items() if k != "plan_hash"}
    if plan.get("schema") != "sg.control-plan.v1" or digest(unsigned) != plan.get(
        "plan_hash"
    ):
        raise Denied("Plan digest mismatch")
    if (
        plan["group_id"] != group_id
        or plan["configuration_hash"] != digest(config)
        or plan["registry_hash"]
        != digest(json.loads((group_path.parent / config["registry"]).read_text()))
        or [t["name"] for t in targets] != [t["name"] for t in plan["targets"]]
    ):
        raise Denied("Group changed; create another plan")
    control = load(plan["control"])
    if Catalog().lookup(control.id).hash != control.hash:
        raise Denied("Control updated; create another plan")
    for target, entry in zip(targets, plan["targets"]):
        pin, state, operational = connection(config, group_path, target)
        if pin["server_id"] != entry["broker_id"]:
            raise Denied("Broker identity changed")
        verify_receipt(
            entry["initial"], pin, read_public(state / "identity.json", "controller")
        )
        if (
            entry["initial"]["control"] != plan["control"]
            or entry["initial"]["request"]["execution_id"] != entry["transaction_id"]
            or entry["initial"]["request"]["operation"] != "status"
        ):
            raise Denied("Initial receipt describes another control")
    return control


def update_step(db, batch, name, status, detail):
    db.execute(
        "INSERT INTO control_steps VALUES (?,?,?,?) ON CONFLICT(batch,target) DO UPDATE SET status=excluded.status, detail=excluded.detail",
        (batch, name, status, json.dumps(detail)),
    )
    db.commit()


def summary(db, batch):
    row = db.execute("SELECT * FROM control_batches WHERE id=?", (batch,)).fetchone()
    if row is None:
        raise Denied("Batch not found")
    result = dict(row)
    result["plan"] = json.loads(result["plan"])
    result["steps"] = [
        dict(target=r["target"], status=r["status"], detail=json.loads(r["detail"]))
        for r in db.execute(
            "SELECT * FROM control_steps WHERE batch=? ORDER BY rowid", (batch,)
        )
    ]
    return result


def run_plan(group_path, journal_path, plan_path, confirm, actor=None):
    if not confirm:
        raise Denied("Explicit approval required")
    actor = actor or "local-uid:" + str(os.getuid())
    config, targets, group_id = configured(group_path, journal_path)
    plan = json.loads(plan_path.read_text())
    control = validate_plan(plan, config, targets, group_id, group_path)
    lockpath = Path(journal_path).with_suffix(".controls.lock")
    with lockpath.open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        db = store(journal_path)
        try:
            existing = db.execute(
                "SELECT status FROM control_batches WHERE id=?", (plan["id"],)
            ).fetchone()
            if existing:
                prior = summary(db, plan["id"])
                resumable = (
                    prior["status"] == "pending_reboot"
                    and any(s["status"] == "queued" for s in prior["steps"])
                    and all(
                        s["status"] in ("queued", "verified_after_reboot")
                        for s in prior["steps"]
                    )
                )
                if not resumable:
                    if existing["status"] == "running":
                        db.execute(
                            "UPDATE control_batches SET status='pending_reconciliation' WHERE id=?",
                            (plan["id"],),
                        )
                        db.commit()
                    return summary(db, plan["id"])
                db.execute(
                    "UPDATE control_batches SET status='running' WHERE id=?",
                    (plan["id"],),
                )
            else:
                db.execute(
                    "INSERT INTO control_batches VALUES (?,?,?,?,?,?)",
                    (
                        plan["id"],
                        group_id,
                        json.dumps(plan),
                        "running",
                        actor,
                        utc_now(),
                    ),
                )
                for target in targets:
                    db.execute(
                        "INSERT INTO control_steps VALUES (?,?,?,?)",
                        (plan["id"], target["name"], "queued", "{}"),
                    )
            db.commit()
            for target, entry in zip(targets, plan["targets"]):
                name, tx = target["name"], entry["transaction_id"]
                if (
                    db.execute(
                        "SELECT status FROM control_steps WHERE batch=? AND target=?",
                        (plan["id"], name),
                    ).fetchone()[0]
                    != "queued"
                ):
                    continue
                detail = dict(before=health(config, target))
                if not all(c["passed"] for c in detail["before"]):
                    update_step(
                        db,
                        plan["id"],
                        name,
                        (
                            "service_failed_no_change"
                            if detail.get("already_compliant")
                            else "precheck_failed"
                        ),
                        detail,
                    )
                    break
                pin, state, operational = connection(config, group_path, target)
                expected = entry["initial"]["result"]["value_after"]
                action_started = False
                try:
                    commercial(config, group_path, control, pin)
                    if entry["decision"] == "observe":
                        detail["already_compliant"] = True
                        update_step(db, plan["id"], name, "verifying", detail)
                        receipt = remote(
                            operational,
                            state,
                            pin,
                            control,
                            tx,
                            "status",
                            plan["plan_hash"],
                            expected,
                        )
                        if not conforming(control, receipt["result"]):
                            raise Denied("Previously compliant value changed")
                    else:
                        detail["preflight"] = remote(
                            operational,
                            state,
                            pin,
                            control,
                            tx,
                            "status",
                            plan["plan_hash"],
                            expected,
                        )
                        if control.declaration["scope"] == "persistent":
                            current = detail["preflight"]["result"]
                            initial = entry["initial"]["result"]
                            blocking = [
                                c
                                for c in current.get("persistence", {}).get(
                                    "conflicts", []
                                )
                                if c.get("blocking")
                            ]
                            if blocking:
                                raise Denied(
                                    "Conflito de configuração persistente: "
                                    + str(blocking[0].get("file", "não resolvido"))
                                )
                            if current.get("boot_id") != initial.get(
                                "boot_id"
                            ) or current.get("persistence", {}).get(
                                "current_file_sha256"
                            ) != initial.get(
                                "persistence", {}
                            ).get(
                                "current_file_sha256"
                            ):
                                raise Denied(
                                    "Arquivo ou boot alterado após o plano; revise e gere outro plano"
                                )
                        if detail["preflight"]["result"]["value_after"] != expected:
                            raise Denied(
                                "Valor alterado após o plano; revise o conflito e gere outro plano"
                            )
                        update_step(db, plan["id"], name, "applying", detail)
                        action_started = True
                        receipt = remote(
                            operational,
                            state,
                            pin,
                            control,
                            tx,
                            "apply",
                            plan["plan_hash"],
                            expected,
                        )
                    detail["receipt"] = receipt
                    detail["after"] = health(config, target)
                    if not all(c["passed"] for c in detail["after"]):
                        raise Denied("Post-change service check failed")
                    persistent = control.declaration["scope"] == "persistent"
                    verified_boot = (
                        receipt["result"]
                        .get("persistence", {})
                        .get("verified_after_reboot")
                    )
                    update_step(
                        db,
                        plan["id"],
                        name,
                        (
                            "verified_after_reboot"
                            if persistent and verified_boot
                            else "pending_reboot" if persistent else "verified"
                        ),
                        detail,
                    )
                    if persistent and not verified_boot:
                        break
                except Exception as exc:
                    detail["error"] = type(exc).__name__
                    if isinstance(exc, Denied):
                        detail["reason"] = str(exc)
                    if action_started:
                        update_step(db, plan["id"], name, "recovering", detail)
                        try:
                            detail["rollback"] = remote(
                                operational,
                                state,
                                pin,
                                control,
                                tx,
                                "rollback",
                                plan["plan_hash"],
                                expected,
                            )
                            detail["after_rollback"] = health(config, target)
                            update_step(
                                db,
                                plan["id"],
                                name,
                                (
                                    "pending_reconciliation"
                                    if detail["rollback"]["result"]
                                    .get("persistence", {})
                                    .get("reboot_required")
                                    else "restored"
                                ),
                                detail,
                            )
                        except Exception as recovery_error:
                            detail["recovery_error"] = type(recovery_error).__name__
                            update_step(
                                db, plan["id"], name, "manual_intervention", detail
                            )
                    else:
                        update_step(
                            db,
                            plan["id"],
                            name,
                            (
                                "service_failed_no_change"
                                if detail.get("already_compliant")
                                else "precheck_failed"
                            ),
                            detail,
                        )
                    break
            done = all(
                r[0] in ("verified", "verified_after_reboot")
                for r in db.execute(
                    "SELECT status FROM control_steps WHERE batch=?", (plan["id"],)
                )
            )
            db.execute(
                "UPDATE control_batches SET status=? WHERE id=?",
                (
                    (
                        "completed"
                        if done
                        else (
                            "pending_reboot"
                            if db.execute(
                                "SELECT 1 FROM control_steps WHERE batch=? AND status='pending_reboot'",
                                (plan["id"],),
                            ).fetchone()
                            else "paused"
                        )
                    ),
                    plan["id"],
                ),
            )
            db.commit()
            return summary(db, plan["id"])
        finally:
            db.close()


def reconcile(group_path, journal_path, batch):
    config, targets, group_id = configured(group_path, journal_path)
    with Path(journal_path).with_suffix(".controls.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        db = store(journal_path)
        try:
            result = summary(db, batch)
            if result["group_id"] != group_id:
                raise Denied("Batch belongs to another group")
            plan = result["plan"]
            control = load(plan["control"])
            approved_checks = plan.get("approved_checks_hash")
            if approved_checks is None and plan.get("configuration_hash") == digest(
                config
            ):
                approved_checks = digest(config.get("checks", []))
            if approved_checks != digest(config.get("checks", [])):
                raise Denied(
                    "Verificações de saúde alteradas após aprovação; revise antes de reconciliar"
                )
            by_name = {t["name"]: t for t in targets}
            steps = {t["target"]: t for t in result["steps"]}
            for entry in plan["targets"]:
                step = steps[entry["name"]]
                if step["status"] == "queued":
                    continue
                target = by_name[entry["name"]]
                pin, state, operational = connection(config, group_path, target)
                if pin["server_id"] != entry["broker_id"]:
                    raise Denied("Changed broker identity")
                receipt = remote(
                    operational,
                    state,
                    pin,
                    control,
                    entry["transaction_id"],
                    "status",
                    plan["plan_hash"],
                    entry["initial"]["result"]["value_after"],
                )
                detail = dict(step["detail"], reconciliation=receipt)
                phase = receipt["result"]["phase"]
                status = (
                    "restored"
                    if phase in ("restored", "compliant")
                    and (
                        receipt["result"].get("local_recoveries")
                        or control.declaration["scope"] == "persistent"
                    )
                    else step["status"]
                )
                if (
                    control.declaration["scope"] == "persistent"
                    and receipt["result"].get("persistence", {}).get("reboot_required")
                    and phase != "applied"
                ):
                    status = "pending_recovery_reboot"
                if control.declaration["scope"] == "persistent" and (
                    phase == "applied"
                    or (phase == "unknown" and entry["decision"] == "observe")
                ):
                    status = (
                        "verified_after_reboot"
                        if receipt["result"]["persistence"]["verified_after_reboot"]
                        else "pending_reboot"
                    )
                    initial_verification = step["status"] in (
                        "pending_reboot",
                        "pending_reconciliation",
                    )
                    changed_boot = receipt["result"].get("boot_id") != entry["initial"][
                        "result"
                    ].get("boot_id")
                    if status != "verified_after_reboot" and changed_boot:
                        detail["reason"] = "Persistência não confirmada após reboot"
                        if entry["decision"] == "observe" or not initial_verification:
                            status = "manual_intervention"
                        else:
                            try:
                                detail["rollback"] = remote(
                                    operational,
                                    state,
                                    pin,
                                    control,
                                    entry["transaction_id"],
                                    "rollback",
                                    plan["plan_hash"],
                                    entry["initial"]["result"]["value_after"],
                                )
                                status = "pending_recovery_reboot"
                            except Exception as exc:
                                detail["recovery_error"] = type(exc).__name__
                                status = "manual_intervention"
                    if status == "verified_after_reboot":
                        detail["after_reboot"] = health(config, target)
                        if not all(c["passed"] for c in detail["after_reboot"]):
                            detail["reason"] = (
                                "Falha de serviço após reboot; recuperação exige revisão"
                            )
                            if entry["decision"] == "observe":
                                status = "service_failed_no_change"
                            elif not initial_verification:
                                status = "manual_intervention"
                            else:
                                detail["rollback"] = remote(
                                    operational,
                                    state,
                                    pin,
                                    control,
                                    entry["transaction_id"],
                                    "rollback",
                                    plan["plan_hash"],
                                    entry["initial"]["result"]["value_after"],
                                )
                                status = "pending_recovery_reboot"
                if (
                    control.declaration["scope"] == "persistent"
                    and phase == "restored"
                    and (
                        receipt["result"]["value_after"] != receipt["result"]["backup"]
                        or not receipt["result"]["persistence"].get(
                            "configuration_restored"
                        )
                    )
                ):
                    status = "manual_intervention"
                update_step(db, batch, target["name"], status, detail)
            if result["status"] in ("running", "pending_reconciliation"):
                db.execute(
                    "UPDATE control_batches SET status='paused' WHERE id=?", (batch,)
                )
                db.commit()
            states = [
                r[0]
                for r in db.execute(
                    "SELECT status FROM control_steps WHERE batch=?", (batch,)
                )
            ]
            if states and all(s == "verified_after_reboot" for s in states):
                db.execute(
                    "UPDATE control_batches SET status='completed' WHERE id=?", (batch,)
                )
                db.commit()
            elif states and all(s == "restored" for s in states):
                db.execute(
                    "UPDATE control_batches SET status='restored' WHERE id=?", (batch,)
                )
                db.commit()
            elif any(
                s
                in (
                    "pending_recovery_reboot",
                    "manual_intervention",
                    "service_failed_no_change",
                )
                for s in states
            ):
                db.execute(
                    "UPDATE control_batches SET status='paused' WHERE id=?", (batch,)
                )
                db.commit()
            return summary(db, batch)
        finally:
            db.close()


def batches(journal, group_id):
    exists = journal.execute(
        "SELECT 1 FROM sqlite_master WHERE name='control_batches'"
    ).fetchone()
    if not exists:
        return []
    journal.row_factory = sqlite3.Row
    return [
        summary(journal, row[0])
        for row in journal.execute(
            "SELECT id FROM control_batches WHERE group_id=? ORDER BY time", (group_id,)
        ).fetchall()
    ]
