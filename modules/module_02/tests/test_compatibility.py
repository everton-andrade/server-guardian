"""Negative and nominal tests for conservative compatibility assessment."""

from __future__ import annotations

from copy import deepcopy

import pytest

from modules.module_02.compatibility import assess_compatibility
from modules.module_02.contracts import SCHEMA_VERSION, field


def section(**values: object) -> dict:
    return {"schema_version": SCHEMA_VERSION, "observations": {
        key: field(value, "collected", "fixture", "test") for key, value in values.items()}}


def cases() -> tuple[dict, dict, dict, dict, dict]:
    return (section(distribution="ubuntu", version="22.04"),
            section(mounts=[]),
            section(interfaces=[], routes4=[], routes6=[], sockets_tcp=[], sockets_tcp6=[]),
            section(installed_packages=[]),
            section(ssh_config={"default_context_ports": [22]}, ufw="inactive"))


def test_supported_target_is_not_approval() -> None:
    result = assess_compatibility(*cases())
    assert result["target"]["state"] == "supported"
    assert result["readiness"] == "review_required"
    assert "SSH_PORT_NOT_OBSERVED" in result["blockers"]
    assert "never authorizes" in result["policy"]


def test_supported_with_listener_still_not_authorized() -> None:
    samples = cases()
    samples[2]["observations"]["sockets_tcp"]["value"] = [
        {"port": 22, "address": "127.0.0.1"}]
    result = assess_compatibility(*samples)
    assert "SSH_PORT_NOT_OBSERVED" not in result["blockers"]
    assert any(item["code"] == "SSH_LISTENER_HINT" for item in result["findings"])
    assert result["readiness"] == "assessment_only"


def test_unknown_target_is_not_supported() -> None:
    samples = cases()
    samples[0]["observations"]["version"] = field(None, "unavailable", "fixture", "test")
    result = assess_compatibility(*samples)
    assert result["target"]["state"] == "unknown"
    assert "TARGET_NOT_VERIFIED" in result["blockers"]


def test_other_os_is_unsupported() -> None:
    samples = cases()
    samples[0]["observations"]["distribution"]["value"] = "debian"
    result = assess_compatibility(*samples)
    assert result["target"]["state"] == "unsupported"


def test_missing_network_data_blocks_changes() -> None:
    samples = cases()
    samples[2]["observations"]["routes6"] = field(None, "permission_denied", "fixture", "test")
    result = assess_compatibility(*samples)
    assert "NETWORK_INCOMPLETE" in result["blockers"]


def test_missing_socket_data_blocks_changes() -> None:
    samples = cases()
    samples[2]["observations"].pop("sockets_tcp6")
    result = assess_compatibility(*samples)
    assert "SOCKETS_INCOMPLETE" in result["blockers"]
    assert "SSH_ACCESS_UNVERIFIED" in result["blockers"]


def test_vpn_and_container_package_hints() -> None:
    samples = cases()
    samples[3]["observations"]["installed_packages"]["value"] = [
        {"name": "wireguard-tools"}, {"name": "docker.io"}]
    codes = {item["code"] for item in assess_compatibility(*samples)["findings"]}
    assert {"VPN_PACKAGE_HINT", "CONTAINER_PACKAGE_HINT"} <= codes


def test_ip6_and_bridge_hints() -> None:
    samples = cases()
    samples[2]["observations"]["interfaces"]["value"] = [
        {"name": "docker0", "addresses": [
            {"family": "inet6", "address": "fe80::1", "prefixlen": 64}]}]
    codes = {item["code"] for item in assess_compatibility(*samples)["findings"]}
    assert "IPV6_PRESENT" in codes
    assert "NETWORK_OVERLAY_HINT" in codes


def test_missing_ufw_is_unknown_not_disabled() -> None:
    samples = cases()
    samples[4]["observations"]["ufw"] = field(None, "permission_denied", "fixture", "test")
    result = assess_compatibility(*samples)
    assert "FIREWALL_STATE_UNKNOWN" in result["blockers"]


def test_input_schema_rejected() -> None:
    samples = list(cases())
    samples[0]["schema_version"] = "invalid"
    with pytest.raises(ValueError, match="schema"):
        assess_compatibility(*samples)


def test_malformed_envelope_rejected() -> None:
    samples = list(cases())
    samples[2]["observations"] = "not-a-dict"
    with pytest.raises(ValueError, match="section"):
        assess_compatibility(*samples)


def test_malformed_lists_are_not_taken_as_confirmed() -> None:
    samples = cases()
    samples[2]["observations"]["interfaces"]["value"] = [{"name": "lo"}, "bad"]
    result = assess_compatibility(*samples)
    assert "NETWORK_INCOMPLETE" in result["blockers"]


def test_no_input_mutation() -> None:
    samples = cases()
    before = deepcopy(samples)
    assess_compatibility(*samples)
    assert samples == before
