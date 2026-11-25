import json
from unittest.mock import patch
import pytest
from operator_flow import Workflow


def test_approval_must_match_plan(tmp_path):
    (tmp_path / "plan.json").write_text(json.dumps({"plan_hash": "expected"}))
    with patch("operator_flow.run_plan") as run:
        with pytest.raises(ValueError):
            Workflow(tmp_path).apply("wrong")
        run.assert_not_called()


def test_plan_never_uses_failed_cached_audit(tmp_path):
    flow = Workflow(tmp_path)
    with patch.object(flow, "audit", side_effect=ValueError("offline")), patch(
        "operator_flow.create_plan"
    ) as plan:
        with pytest.raises(ValueError):
            flow.plan("SG-03-KPTR")
        plan.assert_not_called()


def test_recovery_skips_queued_and_preexisting_policy(tmp_path):
    flow = Workflow(tmp_path)
    (tmp_path / "group.json").write_text(json.dumps({"registry": "/unused"}))
    batch = {
        "plan": {
            "targets": [
                {"name": "a", "decision": "observe"},
                {"name": "b", "decision": "apply"},
            ],
            "control": {},
        },
        "steps": [
            {"target": "a", "status": "verified"},
            {"target": "b", "status": "queued"},
        ],
    }
    with patch.object(flow, "batch", return_value=batch), patch.object(
        flow, "verify", return_value={"status": "paused"}
    ), patch("operator_flow.validate_registry", return_value=[]), patch(
        "operator_flow.load"
    ), patch(
        "operator_flow.remote"
    ) as remote:
        flow.recover(True)
        remote.assert_not_called()
    with pytest.raises(ValueError):
        flow.recover(False)


def test_report_escapes_names_and_omits_internal_details(tmp_path):
    flow = Workflow(tmp_path)
    batch = {
        "id": "x",
        "status": "pending_reboot",
        "plan": {"control": {"control_id": "SG-03-KPTR"}},
        "steps": [
            {
                "target": "<script>",
                "status": "pending_reboot",
                "detail": {"token": "SECRET"},
            }
        ],
    }
    with patch.object(flow, "batch", return_value=batch):
        flow.report()
    text = (tmp_path / "result.html").read_text()
    assert "<script>" not in text and "&lt;script&gt;" in text
    assert "SECRET" not in text + (tmp_path / "result.json").read_text()


def test_empty_group_bootstrap_does_not_allow_audit_before_registration(tmp_path):
    (tmp_path / "targets.json").write_text(
        json.dumps({"schema_version": 1, "targets": []})
    )
    source = tmp_path / "group.json"
    source.write_text(
        json.dumps({"name": "demo", "registry": "targets.json", "checks": []})
    )
    flow = Workflow(tmp_path / "private")
    assert flow.initialize(source)["machines"] == 0
    with pytest.raises(ValueError):
        flow.audit()
    with pytest.raises(ValueError):
        flow.initialize(source)


def test_human_report_translates_states_and_counts_without_changing_json(tmp_path):
    from operator_flow import render_operation

    data = {
        "control": "SG-03-KPTR",
        "status": "pending_recovery_reboot",
        "machines": [
            {"name": "pilot", "status": "pending_recovery_reboot"},
            {"name": "peer", "status": "queued"},
        ],
    }
    original = json.dumps(data, sort_keys=True)
    page = render_operation(data)
    assert "Recuperação aguardando reinicialização" in page
    assert "Na fila: 1" in page and "Total de máquinas: 2" in page
    assert "pending_recovery_reboot" not in page
    assert json.dumps(data, sort_keys=True) == original


def test_fully_restored_report_does_not_invent_queued_peers(tmp_path):
    flow = Workflow(tmp_path)
    batch = {
        "id": "one",
        "status": "restored",
        "plan": {"control": {"control_id": "SG-03-KPTR"}},
        "steps": [{"target": "pilot", "status": "restored"}],
    }
    with patch.object(flow, "batch", return_value=batch):
        view = flow.report()
    assert view["status"] == "restored"
    assert "permanecem na fila" not in (tmp_path / "result.html").read_text()
