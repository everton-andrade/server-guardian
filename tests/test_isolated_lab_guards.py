"""A cached base or inventory entry must not become unearned qualification."""

import hashlib
import json
from types import SimpleNamespace

import pytest

from lab.isolated_controls import Matrix, assert_disk_baseline, verify_cache
from lab.isolation_inventory import inventory
from lab.isolation_report import ADDITIONAL, scopes
from control_catalog import Catalog


def test_cache_corruption_is_rejected(tmp_path):
    image = tmp_path / "base"
    image.write_bytes(b"original image")
    proof = dict(
        algorithm="sha256", digest=hashlib.sha256(image.read_bytes()).hexdigest()
    )
    verify_cache(image, proof)
    image.write_bytes(b"altered image")
    with pytest.raises(ValueError, match="checksum"):
        verify_cache(image, proof)


def test_old_output_cannot_become_a_new_approval(tmp_path):
    manifest = tmp_path / "manifest"
    manifest.write_text("{}")
    args = SimpleNamespace(output=tmp_path, base_manifest=manifest)
    with pytest.raises(FileExistsError):
        Matrix(args)


def test_inherited_policy_rejected():
    class FakeLab:
        def ssh(self, *args, **kwargs):
            return SimpleNamespace(
                returncode=0,
                stdout="/etc/sysctl.d/zzzz-server-guardian-SG-03-KPTR.conf\n",
                stderr="",
            )

    with pytest.raises(ValueError, match="inherited"):
        assert_disk_baseline(FakeLab(), {})


def test_experimental_declarations_do_not_grant_broker_execution():
    data = inventory()
    approved = {r["id"] for r in data["controls"] if r["route"] == "signed_broker"}
    assert approved == {c.id for c in Catalog().controls}
    assert not approved & {
        r["id"] for r in data["controls"] if r["route"] != "signed_broker"
    }
    for row in data["controls"]:
        if row["route"] != "signed_broker":
            assert row["qualification"] == "blocked_product_route" and row["blocking"]
    overlap = next(
        r for r in data["shared_resources"] if r["resource"] == "/etc/login.defs"
    )
    assert {"AUTH-9286", "AUTH-9328"} <= set(overlap["controls"])


def qualification_run(tmp_path):
    rows = [
        dict(control=c.id, scenario="fresh_independent", status="passed")
        for c in Catalog().controls
    ]
    rows += [dict(scenario=s, status="passed") for s in sorted(ADDITIONAL)]
    doc = dict(image=dict(digest="base"), artifact_sha256="candidate", scenarios=rows)
    (tmp_path / "summary.json").write_text(json.dumps(doc))
    return doc


def test_incomplete_scope_cannot_be_published_as_qualified(tmp_path):
    doc = qualification_run(tmp_path)
    scopes([tmp_path])
    doc["scenarios"].pop()
    (tmp_path / "summary.json").write_text(json.dumps(doc))
    with pytest.raises(ValueError, match="Incomplete"):
        scopes([tmp_path])


def test_duplicate_or_failed_scope_cannot_be_published(tmp_path):
    doc = qualification_run(tmp_path)
    with pytest.raises(ValueError, match="Duplicate"):
        scopes([tmp_path, tmp_path])
    doc["scenarios"][0]["status"] = "failed"
    (tmp_path / "summary.json").write_text(json.dumps(doc))
    with pytest.raises(ValueError, match="Unqualified"):
        scopes([tmp_path])


def test_different_artifact_or_base_cannot_share_approval(tmp_path):
    doc = qualification_run(tmp_path)
    other = tmp_path / "other"
    other.mkdir()
    doc["artifact_sha256"] = "untested-update"
    (other / "summary.json").write_text(json.dumps(doc))
    with pytest.raises(ValueError, match="Mixed"):
        scopes([tmp_path, other])


def test_lab_semantic_gate_uses_real_workflow_probe():
    import http.server
    import threading

    from fleet_service import probe
    from lab.isolation_scenarios import json_check

    class Gate(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b'{"healthy":false}')

        def log_message(self, *args):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Gate)
    thread = threading.Thread(target=server.serve_forever)
    thread.start()
    try:
        target = "http://127.0.0.1:" + str(server.server_port)
        assert probe(json_check("gate", target, dict(healthy=False)))
        assert not probe(json_check("gate", target, dict(healthy=True)))
    finally:
        server.shutdown()
        server.server_close()
        thread.join()
