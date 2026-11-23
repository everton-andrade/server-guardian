"""Orchestration, evidence and Module 00 payload contract tests."""

import pytest

from modules.module_02.consolidated import collect_consolidated, validate_section
from modules.module_02.contracts import SCHEMA_VERSION, field
from modules.module_02.evidence import canonical_bytes, evidence_descriptor
from modules.module_02.module00_adapter import provisional_inventory_payload


def _section(values):
    return {"schema_version": SCHEMA_VERSION, "observations": {
        key: field(value, "collected", "fixture", "test")
        for key, value in values.items()}}


def _collectors():
    return {
        "inventory": lambda: _section({"distribution": "ubuntu", "version": "22.04",
                                      "codename": "jammy", "kernel": "5.15", "architecture": "x86_64"}),
        "environment": lambda: _section({"mounts": []}),
        "network": lambda: _section({"interfaces": [], "routes4": [], "routes6": [],
                                     "sockets_tcp": [], "sockets_tcp6": []}),
        "services": lambda: _section({"installed_packages": []}),
        "security": lambda: _section({"ssh_config": {"default_context_ports": [22]},
                                      "ufw": "inactive"}),
    }


def test_consolidated_fixture():
    report = collect_consolidated(_collectors())
    assert report["complete"] is True
    assert report["compatibility"]["target"]["state"] == "supported"
    assert report["compatibility"]["blockers"]


def test_failed_collector_preserves_others():
    collectors = _collectors()

    def broken():
        raise PermissionError("cannot read")

    collectors["network"] = broken
    report = collect_consolidated(collectors)
    assert report["complete"] is False
    assert report["failures"] == {"network": "PermissionError"}
    assert len(report["sections"]) == 4
    assert report["compatibility"] is None


def test_bad_status_rejected():
    section = _section({"foo": "bar"})
    section["observations"]["foo"]["status"] = "invented"
    with pytest.raises(ValueError):
        validate_section("inventory", section)


def test_non_collected_value_rejected():
    section = _section({"foo": "bar"})
    section["observations"]["foo"]["status"] = "unavailable"
    with pytest.raises(ValueError):
        validate_section("inventory", section)


def test_evidence_digest_stable():
    first = evidence_descriptor({"a": 1, "b": 2})
    second = evidence_descriptor({"b": 2, "a": 1})
    assert first == second
    assert first["signature_status"] == "unsigned"


def test_evidence_rejects_nan():
    with pytest.raises(ValueError):
        canonical_bytes({"a": float("nan")})


def test_module00_adapter_validated():
    result = provisional_inventory_payload(_collectors()["inventory"]())
    assert result == {"distribution": "ubuntu", "version": "22.04", "codename": "jammy",
                      "kernel": "5.15", "architecture": "x86_64"}
    assert "hostname" not in result


def test_module00_adapter_fails_closed():
    incomplete = _section({"distribution": "ubuntu"})
    with pytest.raises(ValueError):
        provisional_inventory_payload(incomplete)


def test_bad_registry_rejected():
    with pytest.raises(ValueError):
        collect_consolidated({"inventory": _collectors()["inventory"]})
