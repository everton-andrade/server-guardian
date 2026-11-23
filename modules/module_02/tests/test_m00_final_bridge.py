"""Check raw artifact hash binding and conservative receipt handling."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from modules.module_02.adapters.sg00_receipts import (
    ReceiptUnavailable, classify_receipt, require_real_authorization,
)
from modules.module_02.adapters.sg00_signing import manifest_for
from modules.module_02.client_evidence import build_report
from modules.module_02.client_final import build_final_report
from modules.module_02.snapshot import collect_manifest


def sample(tmp_path: Path):
    audited = tmp_path / "audited"
    audited.mkdir()
    (audited / "config").write_text("before")
    before = collect_manifest(audited)
    (audited / "config").write_text("after")
    after = collect_manifest(audited)
    evidence = build_report(before, after)
    declaration = {
        "schema_version": "sg02-expected-changes-1",
        "expected_changes": {"created": [], "removed": [], "modified": ["config"]},
    }
    report = build_final_report(before, after, evidence, declaration)
    values = {"before": before, "after": after,
              "evidence": evidence, "declaration": declaration}
    paths = {}
    for name, value in values.items():
        path = tmp_path / f"{name}.json"
        path.write_text(json.dumps(value))
        paths[name] = path
    paths["report"] = tmp_path / "client.md"
    paths["report"].write_text(report)
    return before, after, evidence, declaration, report, paths


def test_raw_bytes_bound(tmp_path):
    from uuid import uuid4
    before, after, evidence, declaration, report, paths = sample(tmp_path)
    manifest = manifest_for(before, after, evidence, declaration, report,
                            str(uuid4()), paths)
    assert manifest["schema_version"] == "sg02-signed-manifest-2"
    assert set(manifest["stored_artifacts_sha256"]) == set(paths)
    paths["before"].write_text(paths["before"].read_text() + " ")
    new_manifest = manifest_for(before, after, evidence, declaration, report,
                                manifest["execution_id"], paths)
    assert new_manifest["stored_artifacts_sha256"] != manifest["stored_artifacts_sha256"]


def test_symlink_rejected(tmp_path):
    from uuid import uuid4
    before, after, evidence, declaration, report, paths = sample(tmp_path)
    paths["before"].unlink()
    paths["before"].symlink_to(paths["after"])
    with pytest.raises(OSError):
        manifest_for(before, after, evidence, declaration, report, str(uuid4()), paths)


@pytest.mark.parametrize("receipt,reason", [
    (None, "no_receipt"),
    ({"fixture_only": True, "verified": True}, "fixture_not_real_execution"),
    ({"verified": True, "authorization_verified": True},
     "real_receipt_contract_not_available"),
])
def test_never_promotes_untrusted_receipt(receipt, reason):
    state = classify_receipt(receipt)
    assert state["authorization_verified"] is False
    assert state["reason"] == reason
    with pytest.raises(ReceiptUnavailable):
        require_real_authorization(receipt)
