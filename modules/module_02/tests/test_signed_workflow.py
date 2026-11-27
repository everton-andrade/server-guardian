"""End-to-end signed report workflow without networking or root access."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from uuid import uuid4

from modules.module_02.adapters import sg00_signing
from modules.module_02.client_evidence import build_report
from modules.module_02.client_final import build_final_report, main
from modules.module_02.snapshot import collect_manifest


def documents(tmp_path):
    audited = tmp_path / "audited"
    audited.mkdir()
    (audited / "config").write_text("old", encoding="utf-8")
    before = collect_manifest(audited)
    (audited / "config").write_text("new", encoding="utf-8")
    after = collect_manifest(audited)
    evidence = build_report(before, after)
    declaration = {"schema_version": "sg02-expected-changes-1",
                   "expected_changes": {"created": [], "removed": [],
                                        "modified": ["config"]}}
    paths = {}
    for name, value in zip(("before", "after", "evidence", "declaration"),
                           (before, after, evidence, declaration)):
        path = tmp_path / (name + ".json")
        path.write_text(json.dumps(value), encoding="utf-8")
        paths[name] = path
    report = tmp_path / "client.md"
    report.write_text(build_final_report(before, after, evidence, declaration),
                      encoding="utf-8")
    paths["output"] = report
    paths["signed-envelope"] = tmp_path / "signed.json"
    return paths


def test_cli_sign_and_verify_and_detect_tampering(tmp_path, monkeypatch):
    paths = documents(tmp_path)
    execution_id = str(uuid4())
    def fake_sign(data):
        return {"schema_version": "sg02-verified-signature-1",
                "manifest": data, "manifest_sha256": sg00_signing.digest(data),
                "module00_bundle": {"record": {}},
                "authorization_verified": False}
    monkeypatch.setattr(sg00_signing, "sign_manifest", fake_sign)
    monkeypatch.setattr(sg00_signing, "verify_envelope", lambda env, m: env["manifest"] == m)
    argv = ["client_final", "sign"]
    for name, path in paths.items():
        argv.extend(("--" + name, str(path)))
    argv.extend(("--execution-id", execution_id))
    monkeypatch.setattr(sys, "argv", argv)
    assert main() == 0
    assert paths["signed-envelope"].exists()
    assert main() == 2  # no overwrite
    monkeypatch.setattr(sys, "argv", [argv[0], "verify-signed", *argv[2:]])
    assert main() == 0
    paths["after"].write_text('{"tampered":true}', encoding="utf-8")
    assert main() != 0


def test_unsigned_workflow_still_works(tmp_path, monkeypatch):
    paths = documents(tmp_path)
    argv = ["client_final", "verify"]
    for key in ("before", "after", "evidence", "declaration", "output"):
        argv.extend(("--" + key, str(paths[key])))
    monkeypatch.setattr(sys, "argv", argv)
    assert main() == 0
