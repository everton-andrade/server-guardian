"""Offline, synthetic M07 parser, benchmark and history tests."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, cast
from uuid import uuid4

import pytest

from modules.module_07.benchmark import BenchmarkError, compare_audits
from modules.module_07.history import HistoryError, export_audit, verify_export
from modules.module_07.lynis_parser import LynisParseError, parse_report

FIXTURES = Path(__file__).parent / "fixtures"


def _audit(name: str, server_id: str) -> dict[str, Any]:
    parsed = parse_report((FIXTURES / name).read_bytes())
    return {"server_id": server_id, "lynis": parsed.to_dict()}


def test_parser_keeps_original_order_and_duplicates() -> None:
    parsed = parse_report((FIXTURES / "lynis_before.dat").read_bytes())
    assert parsed.hardening_index == 62
    assert parsed.version == "3.1.2"
    assert parsed.tests_executed == ("AUTH-1000", "FIRE-4512", "SSH-7408")
    assert len(parsed.warnings) == 2
    assert parsed.entries[0] == ("lynis_version", "3.1.2")
    repeated = parse_report(
        b"hardening_index=40\nlynis_version=3\nwarning[]=x\nwarning[]=x\n"
    )
    assert repeated.warnings == ("x", "x")


def test_parser_missing_and_duplicate_index_fail_closed() -> None:
    for content in (
        b"hardening_index=20\nhardening_index=99\nlynis_version=3\n",
        b"hardening_index=101\nlynis_version=3\n",
        b"lynis_version=3\n",
    ):
        parsed = parse_report(content)
        assert parsed.hardening_index is None
        assert "hardening_index_missing_or_invalid" in parsed.problems


def test_parser_rejects_unsafe_payload() -> None:
    for payload in (b"foo=\xff\n", b"x=\x00\n"):
        with pytest.raises(LynisParseError):
            parse_report(payload)


def test_index_improvement_does_not_suppress_regression() -> None:
    identifier = str(uuid4())
    result = compare_audits(
        _audit("lynis_before.dat", identifier),
        _audit("lynis_after.dat", identifier),
    )
    assert result["hardening_index_delta"] == 20
    assert result["regression_status"] == "DETECTED"
    assert result["new_warnings"] == ["SSH-7408|root login permitted"]
    assert result["resolved_warnings"] == [
        "AUTH-1000|password authentication enabled"
    ]
    assert result["newly_skipped_tests"] == ["FIRE-4512"]
    assert result["new_suggestions"] == [
        "AUTH-9286|restrict sudo access"
    ]


def test_benchmark_rejects_cross_machine_and_invalid_score() -> None:
    first = _audit("lynis_before.dat", str(uuid4()))
    second = _audit("lynis_after.dat", str(uuid4()))
    with pytest.raises(BenchmarkError, match="cross_server"):
        compare_audits(first, second)
    second["server_id"] = first["server_id"]
    cast(dict[str, Any], second["lynis"])["hardening_index"] = True
    with pytest.raises(BenchmarkError, match="invalid_hardening_index"):
        compare_audits(first, second)


def test_duplicate_findings_stay_counted() -> None:
    identifier = str(uuid4())
    first = {"server_id": identifier, "lynis": {"warnings": ["a"]}}
    second = {"server_id": identifier, "lynis": {"warnings": ["a", "a"]}}
    assert compare_audits(first, second)["new_warnings"] == ["a"]


def test_history_roundtrip_and_sha256_tamper(tmp_path: Path) -> None:
    document = _audit("lynis_before.dat", str(uuid4()))
    target = export_audit(tmp_path, "audit_0001", document)
    assert verify_export(target)
    manifest = json.loads((target / "manifest.json").read_text())
    raw = (target / "audit.json").read_bytes()
    assert (
        manifest["files"]["audit.json"]["sha256"]
        == hashlib.sha256(raw).hexdigest()
    )
    with pytest.raises(HistoryError, match="already_exists"):
        export_audit(tmp_path, "audit_0001", document)
    (target / "audit.html").write_bytes(b"tampered")
    assert not verify_export(target)


def test_history_rejects_symlink_and_invalid_id(tmp_path: Path) -> None:
    document = _audit("lynis_before.dat", str(uuid4()))
    with pytest.raises(HistoryError, match="invalid_audit_id"):
        export_audit(tmp_path, "../escaped", document)
    alias = tmp_path / "symlink"
    alias.symlink_to(tmp_path, target_is_directory=True)
    with pytest.raises(HistoryError, match="history_root"):
        export_audit(alias, "audit_2", document)
