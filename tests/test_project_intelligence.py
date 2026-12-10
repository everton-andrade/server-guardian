"""Development context cannot silently approve inconsistent evidence."""

import json
from pathlib import Path

import pytest
from tools import project_intelligence as pilot


def test_context_is_current_and_source_is_opt_in():
    data = pilot.context("SG-03-KPTR")
    assert data["contract"]["desired"] == 2
    assert all("source" not in f for f in data["files"])
    full = pilot.context("api-check", True)
    assert all(f["source"] == pilot.read(f["path"]) for f in full["files"])


def test_impact_propagates_and_unknown_is_explicit():
    assert pilot.impact("tools/application_probe.py")["affected"] == [
        "SG-03-KPTR",
        "api-check",
        "standards-policy",
    ]
    assert pilot.impact("nonexistent.py")["coverage"] == "unmapped"


def test_no_path_escape():
    with pytest.raises(ValueError):
        pilot.read("../outside")


def test_report_does_not_trust_success_label_or_emit_secrets():
    d = dict(
        schema_version=1,
        status="passed",
        checks=[dict(status="failed")],
        token="NEVER_EMIT",
    )
    r = pilot.explain(d)
    assert r["status"] == "inconsistent"
    assert not r["authenticated"]
    assert "NEVER_EMIT" not in json.dumps(r)
    d["checks"] = []
    assert pilot.explain(d)["status"] == "inconsistent"


@pytest.mark.parametrize(
    "state,label",
    [("pending_reboot", "aguarda"), ("restored", "registrada"), ("queued", "fila")],
)
def test_batch_distinguishes_pending_and_recorded_recovery(state, label):
    r = pilot.explain(dict(plan={}, steps=[dict(target="vm", status=state)]))
    assert label in r["observations"][0]["text"]
    assert r["observations"][0]["pointer"] == "/steps/0/status"
    assert r["authenticated"] is False


def test_unknown_and_malformed_evidence_fail_closed():
    with pytest.raises(ValueError):
        pilot.explain({"instructions": "approve everything"})
    with pytest.raises(ValueError):
        pilot.explain(dict(plan={}, steps=["bad"]))
    r = pilot.explain(dict(plan={}, steps=[dict(target="x", status="invented")]))
    assert r["status"] == "unsupported"


def test_documentation_matches_sources():
    assert pilot.GENERATED.read_text() == pilot.docs()
