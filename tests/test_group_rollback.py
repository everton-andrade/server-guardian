"""Local integration of explicit target groups and durable broker recovery."""
import json
import sqlite3
from uuid import uuid4

import pytest

import orchestrator
from sg00.evidence_chain import append
from sg00.identity import identity_create
from sg00.security import RejectedRequest
from sg_hardlinks import transition


@pytest.mark.parametrize("workers", [1, 4])
def test_selected_group_continues_after_timeout(tmp_path, monkeypatch, workers):
    controller = tmp_path / "controller"
    identity_create(controller, "controller")
    entries = []
    states = {}
    for name in ("pilot", "offline", "other-group"):
        state = tmp_path / name
        public = identity_create(state, "agent")
        states[public["id"]] = state
        ssh = tmp_path / (name + ".ssh")
        ssh.write_text("")
        hosts = tmp_path / (name + ".hosts")
        hosts.write_text("")
        entries.append(dict(
            name=name, server_id=public["id"], ssh_config=str(ssh),
            known_hosts=str(hosts), controller_state=str(controller),
            agent_public=str(state / "identity.json"),
        ))
    registry = tmp_path / "selected-group.json"
    registry.write_text(json.dumps({"schema_version": 1, "targets": entries[:2]}))
    contacted = []

    def exchange(ssh, hosts, controller_state, agent):
        contacted.append(agent["id"])
        if agent["id"] == entries[1]["server_id"]:
            raise RejectedRequest("SSH timeout")
        request_id = str(uuid4())
        inventory = {"hostname": "pilot"}
        manifest, digest = append(
            states[agent["id"]], request_id, agent["id"], inventory,
        )
        return dict(
            status="success", server_id=agent["id"], request_id=request_id,
            evidence_manifest_hash=digest,
            result=dict(inventory=inventory, evidence_manifest=manifest),
        )

    monkeypatch.setattr(orchestrator, "exchange", exchange)
    journal = tmp_path / "journal" / "audit.db"
    result = orchestrator.run(registry, journal, workers)
    assert {r["target"]: r["status"] for r in result["results"]} == {
        "pilot": "success", "offline": "pending_reconciliation",
    }
    assert set(contacted) == {entry["server_id"] for entry in entries[:2]}
    assert orchestrator.Journal(journal).rows(result["run_id"]) == result["results"]


@pytest.mark.parametrize("interrupt_after_write", [False, True])
def test_interrupted_rollback_can_resume_without_touching_other_targets(
    tmp_path, interrupt_after_write,
):
    values = {"pilot": 0, "peer": 1, "other-group": 0}
    journal = tmp_path / "pilot.sqlite3"
    request = {"execution_id": str(uuid4()), "operation": "apply"}

    def write(value):
        values["pilot"] = value

    with sqlite3.connect(journal) as db:
        transition(db, request, "boot", lambda: values["pilot"], write)
    request["operation"] = "rollback"

    def interrupted(value):
        if interrupt_after_write:
            write(value)
        raise OSError("injected interruption")

    with sqlite3.connect(journal) as db, pytest.raises(OSError):
        transition(db, request, "boot", lambda: values["pilot"], interrupted)
    with sqlite3.connect(journal) as db:
        assert db.execute("SELECT phase FROM changes").fetchone() == ("restoring",)
        result = transition(db, request, "boot", lambda: values["pilot"], write)
        assert result["phase"] == "restored"
        repeated = transition(db, request, "boot", lambda: values["pilot"], write)
        assert repeated["value_after"] == 0
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
    assert values == {"pilot": 0, "peer": 1, "other-group": 0}
