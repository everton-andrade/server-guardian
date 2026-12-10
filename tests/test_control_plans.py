"""Pilot safety and approval boundaries using real signed initial receipts."""

import json
from uuid import uuid4

import pytest

import control_plans as plans
from control_catalog import Catalog
from control_broker import request_new
from p2_execution_receipts import initialize_key, public_identity, _signed_document
from sg00.identity import identity_create


def setup_group(tmp_path, monkeypatch, compliant=False, observed=None):
    controller = tmp_path / "controller"
    identity_create(controller, "controller")
    entries, broker_states = [], {}
    config = dict(name="test", registry="targets.json", checks=[], hardening={})
    for name in ("pilot", "peer"):
        agent = tmp_path / name
        public = identity_create(agent, "agent")
        ssh = tmp_path / (name + ".ssh")
        ssh.write_text("")
        hosts = tmp_path / (name + ".hosts")
        hosts.write_text("")
        broker = tmp_path / (name + "-broker")
        broker.mkdir(mode=0o700)
        initialize_key(broker, require_root=False)
        pin = dict(public_identity(broker, require_root=False), server_id=str(uuid4()))
        pinpath = tmp_path / (name + "-pin.json")
        pinpath.write_text(json.dumps(pin))
        config["hardening"][name] = dict(
            broker_pin=str(pinpath), controller_state=str(controller)
        )
        entries.append(
            dict(
                name=name,
                server_id=public["id"],
                agent_public=str(agent / "identity.json"),
                controller_state=str(controller),
                ssh_config=str(ssh),
                known_hosts=str(hosts),
            )
        )
        broker_states[pin["server_id"]] = broker
    (tmp_path / "targets.json").write_text(
        json.dumps(dict(schema_version=1, targets=entries))
    )
    group = tmp_path / "group.json"
    group.write_text(json.dumps(config))
    calls = []

    def remote(target, state, pin, control, tx, action, hash, expected):
        calls.append((target["name"], action))
        req = request_new(state, pin, control, tx, action, hash, expected)
        current = observed[0] if observed is not None else 0
        result = dict(
            value_before=current,
            value_after=control.desired if action == "apply" or compliant else current,
            phase="applied" if action == "apply" else "restored",
            applicable=True,
        )
        return _signed_document(
            broker_states[pin["server_id"]],
            dict(
                schema="sg.controls.receipt.v1",
                control=control.declaration,
                request=req,
                result=result,
            ),
            require_root=False,
        )

    monkeypatch.setattr(plans, "remote", remote)
    monkeypatch.setattr(
        plans, "health", lambda *args: [dict(name="service", passed=True)]
    )
    return group, tmp_path / "journal" / "state.sqlite", calls


def test_failed_pilot_restores_and_never_applies_peer(tmp_path, monkeypatch):
    group, journal, calls = setup_group(tmp_path, monkeypatch)
    path = tmp_path / "plan.json"
    plans.create_plan(group, journal, "SG-03-DMESG", path)
    calls.clear()
    count = [0]

    def health(*args):
        count[0] += 1
        return [dict(name="service", passed=count[0] != 2)]

    monkeypatch.setattr(plans, "health", health)
    result = plans.run_plan(group, journal, path, True)
    assert result["status"] == "paused"
    assert calls == [("pilot", "status"), ("pilot", "apply"), ("pilot", "rollback")]
    assert [s["status"] for s in result["steps"]] == ["restored", "queued"]
    plans.run_plan(group, journal, path, True)
    assert len(calls) == 3


def test_baseline_failure_prevents_mutation_and_tampered_plan_denied(
    tmp_path, monkeypatch
):
    group, journal, calls = setup_group(tmp_path, monkeypatch)
    path = tmp_path / "plan.json"
    plan = plans.create_plan(group, journal, "SG-03-DMESG", path)
    calls.clear()
    with pytest.raises(ValueError, match="approval"):
        plans.run_plan(group, journal, path, False)
    monkeypatch.setattr(
        plans, "health", lambda *args: [dict(name="already-broken", passed=False)]
    )
    assert plans.run_plan(group, journal, path, True)["status"] == "paused"
    assert calls == []
    plan["pilot"] = "peer"
    path.write_text(json.dumps(plan))
    with pytest.raises(ValueError, match="digest"):
        plans.run_plan(group, journal, path, True)


def test_new_plan_observes_compliant_target_without_new_backup_owner(
    tmp_path, monkeypatch
):
    from control_catalog import load

    runtime = load(dict(Catalog().lookup("SG-03-DMESG").declaration, scope="runtime"))

    class RuntimeCatalog:
        def lookup(self, control_id):
            return runtime

    monkeypatch.setattr(plans, "Catalog", RuntimeCatalog)
    group, journal, calls = setup_group(tmp_path, monkeypatch, compliant=True)
    path = tmp_path / "plan.json"
    plans.create_plan(group, journal, "SG-03-DMESG", path)
    calls.clear()
    result = plans.run_plan(group, journal, path, True)
    assert result["status"] == "completed"
    assert calls == [("pilot", "status"), ("peer", "status")]
    assert all(s["detail"]["already_compliant"] for s in result["steps"])


def test_changed_initial_value_pauses_before_apply_and_preserves_peer(
    tmp_path, monkeypatch
):
    observed = [0]
    group, journal, calls = setup_group(tmp_path, monkeypatch, observed=observed)
    path = tmp_path / "plan.json"
    plans.create_plan(group, journal, "SG-03-KPTR", path)
    observed[0] = 1
    calls.clear()
    result = plans.run_plan(group, journal, path, True)
    assert result["status"] == "paused"
    assert [s["status"] for s in result["steps"]] == ["precheck_failed", "queued"]
    assert calls == [("pilot", "status")]
    assert "Valor alterado" in result["steps"][0]["detail"]["reason"]


def test_persistent_batch_waits_for_each_boot_before_advancing(tmp_path, monkeypatch):
    group, journal, calls = setup_group(tmp_path, monkeypatch)
    path = tmp_path / "persistent-plan.json"
    plan = plans.create_plan(group, journal, "SG-03-KPTR", path)
    original = plans.remote
    applied = set()
    booted = set()

    def broker(*args):
        result = original(*args)
        name = args[0]["name"]
        operation = args[5]
        if operation == "apply":
            applied.add(name)
        if name in applied:
            result["result"].update(phase="applied", value_after=2)
        result["result"]["persistence"] = dict(
            verified_after_reboot=name in booted, file_matches=name in applied
        )
        return result

    monkeypatch.setattr(plans, "remote", broker)
    calls.clear()
    result = plans.run_plan(group, journal, path, True)
    assert result["status"] == "pending_reboot" and applied == {"pilot"}
    plans.run_plan(group, journal, path, True)
    assert applied == {"pilot"}
    booted.add("pilot")
    plans.reconcile(group, journal, plan["id"])
    result = plans.run_plan(group, journal, path, True)
    assert result["status"] == "pending_reboot" and applied == {"pilot", "peer"}
    booted.add("peer")
    assert plans.reconcile(group, journal, plan["id"])["status"] == "completed"


def test_recovery_pending_reboot_is_not_reported_as_verified(tmp_path, monkeypatch):
    group, journal, calls = setup_group(tmp_path, monkeypatch)
    path = tmp_path / "plan.json"
    plan = plans.create_plan(group, journal, "SG-03-KPTR", path)
    plans.run_plan(group, journal, path, True)
    with plans.store(journal) as db:
        db.execute(
            "UPDATE control_steps SET status='verified_after_reboot' WHERE batch=?",
            (plan["id"],),
        )
        db.execute(
            "UPDATE control_batches SET status='completed' WHERE id=?", (plan["id"],)
        )
        db.commit()
    original = plans.remote

    def restoring(*args):
        receipt = original(*args)
        receipt["result"].update(
            phase="restoring", persistence={"reboot_required": True}
        )
        return receipt

    monkeypatch.setattr(plans, "remote", restoring)
    result = plans.reconcile(group, journal, plan["id"])
    assert result["status"] == "paused"
    assert all(s["status"] == "pending_recovery_reboot" for s in result["steps"])
