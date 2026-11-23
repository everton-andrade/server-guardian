"""Signing adapter: real hashes, mock public M00 contract, fail-closed cases."""

from __future__ import annotations

import copy
import json
import sys
import uuid

import pytest

from modules.module_02.client_evidence import build_report
from modules.module_02.client_final import build_final_report
from modules.module_02.remote_signature import (
    digest, main, prepare_manifest, sign_evidence, verify_binding,
)
from modules.module_02.snapshot import collect_manifest


def sample(tmp_path):
    root = tmp_path / "etc"
    root.mkdir()
    (root / "file").write_text("before")
    before = collect_manifest(root)
    (root / "file").write_text("after")
    after = collect_manifest(root)
    evidence = build_report(before, after)
    declaration = {"schema_version": "sg02-expected-changes-1",
                   "expected_changes": {"created": [], "removed": [],
                                        "modified": ["file"]}}
    report = build_final_report(before, after, evidence, declaration)
    execution_id = str(uuid.uuid4())
    return before, after, evidence, declaration, report, execution_id


def test_real_manifest_hashes(tmp_path):
    before, after, evidence, declaration, report, execution_id = sample(tmp_path)
    doc = prepare_manifest(before, after, evidence, declaration, report, execution_id)
    assert doc["before_sha256"] == digest(before)
    assert doc["after_sha256"] == digest(after)
    assert doc["comparison_sha256"] == digest(evidence["comparison"])
    assert doc["authorization_verified"] is False


def test_exact_m00_call(tmp_path):
    data = sample(tmp_path)
    doc = prepare_manifest(*data)
    called = []

    def signer(*args):
        called.append(args)
        return {"receipt": "opaque"}

    envelope = sign_evidence(doc, signer)
    assert called == [(data[-1], digest(doc), doc["before_sha256"],
                       doc["after_sha256"], doc["comparison_sha256"])]
    assert verify_binding(envelope, doc)
    assert envelope["signature_verified"] is False


def test_tamper_rejected(tmp_path):
    doc = prepare_manifest(*sample(tmp_path))
    envelope = sign_evidence(doc, lambda *args: {"receipt": "opaque"})
    altered = copy.deepcopy(doc)
    altered["comparison_sha256"] = "0" * 64
    assert not verify_binding(envelope, altered)
    envelope["authorization_verified"] = True
    assert not verify_binding(envelope, doc)


def test_changed_comparison_rejected(tmp_path):
    before, after, evidence, declaration, report, execution_id = sample(tmp_path)
    evidence["comparison"]["counts"]["modified"] = 0
    with pytest.raises(ValueError):
        prepare_manifest(before, after, evidence, declaration, report, execution_id)


def test_report_mismatch_rejected(tmp_path):
    before, after, evidence, declaration, report, execution_id = sample(tmp_path)
    with pytest.raises(ValueError):
        prepare_manifest(before, after, evidence, declaration,
                         report + "modified", execution_id)


def test_missing_signer_explicit(tmp_path, monkeypatch):
    import modules.module_02.remote_signature as remote
    doc = prepare_manifest(*sample(tmp_path))

    def absent():
        raise RuntimeError("not installed")

    monkeypatch.setattr(remote, "_m00_signer", absent)
    with pytest.raises(RuntimeError):
        sign_evidence(doc)


@pytest.mark.parametrize("response", [{}, [], None, "signed", {"bad": float("nan")}])
def test_invalid_m00_response_rejected(tmp_path, response):
    doc = prepare_manifest(*sample(tmp_path))
    with pytest.raises((ValueError, TypeError)):
        sign_evidence(doc, lambda *args: response)


def test_cli_binding_roundtrip(tmp_path, monkeypatch, capsys):
    data = sample(tmp_path)
    names = ("before", "after", "evidence", "declaration")
    args = ["sign", "--execution-id", data[-1]]
    for name, value in zip(names, data[:4]):
        path = tmp_path / f"{name}.json"
        path.write_text(json.dumps(value))
        args.extend((f"--{name}", str(path)))
    report_path = tmp_path / "client-final.md"
    report_path.write_text(data[4])
    out = tmp_path / "sg02-remote.json"
    args.extend(("--client-report", str(report_path), "--output", str(out)))
    import modules.module_02.remote_signature as remote
    monkeypatch.setattr(remote, "_m00_signer", lambda: lambda *args: {"receipt": "opaque"})
    monkeypatch.setattr(sys, "argv", ["remote_signature", *args])
    assert main() == 0
    assert out.stat().st_mode & 0o777 == 0o600
    assert main() == 2
    monkeypatch.setattr(sys, "argv", ["remote_signature", "check-binding", *args[1:]])
    assert main() == 0
    assert "signature_verified=no" in capsys.readouterr().out
    out.write_text(out.read_text() + " ")
    # JSON whitespace is not integrity-protected here; canonical object is checked.
    assert main() == 0
    report_path.write_text(report_path.read_text() + "tamper")
    assert main() == 2


def test_sign_refuses_output_inside_etc(tmp_path, monkeypatch):
    data = sample(tmp_path)
    args = ["remote_signature", "sign", "--execution-id", data[-1]]
    for name, value in zip(("before", "after", "evidence", "declaration"), data):
        path = tmp_path / f"{name}.json"
        path.write_text(json.dumps(value))
        args.extend((f"--{name}", str(path)))
    report = tmp_path / "client-final.md"
    report.write_text(data[4])
    args += ["--client-report", str(report), "--output", str(tmp_path / "etc" / "out.json")]
    monkeypatch.setattr(sys, "argv", args)
    assert main() == 2
