"""Conservative, read-only hardening prerequisites for Ubuntu Server 22.04.

Findings are advisory. No result authorizes a hardening operation. Unknown
signals remain unknown instead of being interpreted as negative evidence.
"""

from __future__ import annotations

from typing import Any

from .contracts import SCHEMA_VERSION, utc_now
from .environment import collect_environment
from .inventory import collect_inventory
from .network import collect_network
from .security import collect_security
from .services_packages import collect_services_packages

_MAX_ITEMS = 50000
_VPN_TOKENS = ("wireguard", "openvpn", "strongswan", "tailscale", "zerotier")
_CONTAINER_TOKENS = ("docker", "containerd", "podman", "kubernetes", "kubelet")


def _observations(section: Any) -> dict[str, Any]:
    if not isinstance(section, dict) or not isinstance(section.get("observations"), dict):
        raise ValueError("Invalid observation section")
    observations = section["observations"]
    if len(observations) > 100:
        raise ValueError("Too many observation fields")
    return observations


def _value(section: Any, name: str) -> Any:
    observation = _observations(section).get(name)
    if not isinstance(observation, dict):
        return None
    if observation.get("status") != "collected":
        return None
    return observation.get("value")


def _records(section: Any, name: str) -> list[dict[str, Any]] | None:
    data = _value(section, name)
    if not isinstance(data, list) or len(data) > _MAX_ITEMS:
        return None
    if any(not isinstance(item, dict) for item in data):
        return None
    return data


def _finding(code: str, severity: str, state: str, rationale: str,
             signals: list[str]) -> dict[str, Any]:
    return {"code": code, "severity": severity, "state": state,
            "rationale": rationale, "signals": signals}


def _target(inventory: dict[str, Any]) -> dict[str, Any]:
    distro = _value(inventory, "distribution")
    version = _value(inventory, "version")
    supported = distro == "ubuntu" and version == "22.04"
    verified = isinstance(distro, str) and isinstance(version, str)
    return {"state": "supported" if supported else "unsupported" if verified else "unknown",
            "distribution": distro, "version": version}


def _network_findings(network: dict[str, Any]) -> list[dict[str, Any]]:
    findings = []
    interfaces = _records(network, "interfaces")
    routes4 = _records(network, "routes4")
    routes6 = _records(network, "routes6")
    sockets = _records(network, "sockets_tcp")
    sockets6 = _records(network, "sockets_tcp6")
    if interfaces is None or routes4 is None or routes6 is None:
        findings.append(_finding("NETWORK_INCOMPLETE", "blocker", "unknown",
                                 "Network layout is not fully verified; avoid routing, firewall and IPv6 changes.",
                                 ["network.interfaces", "network.routes4", "network.routes6"]))
    else:
        names = [str(row.get("name", "")) for row in interfaces]
        if any(name.startswith(("wg", "tun", "tap", "docker", "br-", "veth", "virbr"))
               for name in names):
            findings.append(_finding("NETWORK_OVERLAY_HINT", "caution", "detected",
                                     "Virtual, tunnel or bridge interface detected; validate its purpose.",
                                     ["network.interfaces"]))
        ipv6 = any(row.get("addresses") and any(
            isinstance(address, dict) and address.get("family") == "inet6"
            for address in row["addresses"])
            for row in interfaces)
        if ipv6 or bool(routes6):
            findings.append(_finding("IPV6_PRESENT", "caution", "detected",
                                     "IPv6 is configured; do not disable it without dependency assessment.",
                                     ["network.interfaces", "network.routes6"]))
        if any(row.get("destination") == "default" for row in routes4 + routes6):
            findings.append(_finding("DEFAULT_ROUTE_PRESENT", "info", "detected",
                                     "Default routing exists; preserve administrative connectivity.",
                                     ["network.routes4", "network.routes6"]))
    if sockets is None or sockets6 is None:
        findings.append(_finding("SOCKETS_INCOMPLETE", "blocker", "unknown",
                                 "Listening ports are not completely verified; firewall changes need further checks.",
                                 ["network.sockets_tcp", "network.sockets_tcp6"]))
    return findings


def _package_findings(services: dict[str, Any]) -> list[dict[str, Any]]:
    packages = _records(services, "installed_packages")
    if packages is None:
        return [_finding("PACKAGES_UNKNOWN", "caution", "unknown",
                         "Installed packages are unavailable; service dependencies may be missed.",
                         ["services.installed_packages"])]
    names = [str(record.get("name", "")).lower() for record in packages]
    result = []
    for code, tokens, label in (("VPN_PACKAGE_HINT", _VPN_TOKENS, "VPN"),
                                ("CONTAINER_PACKAGE_HINT", _CONTAINER_TOKENS, "container")):
        if any(any(token in name for token in tokens) for name in names):
            result.append(_finding(code, "caution", "detected",
                                   f"{label} software is installed; verify actual usage before hardening.",
                                   ["services.installed_packages"]))
    return result


def _security_findings(security: dict[str, Any], network: dict[str, Any]) -> list[dict[str, Any]]:
    findings = []
    ssh_config = _value(security, "ssh_config")
    tcp4 = _records(network, "sockets_tcp")
    tcp6 = _records(network, "sockets_tcp6")
    if not isinstance(ssh_config, dict) or tcp4 is None or tcp6 is None:
        findings.append(_finding("SSH_ACCESS_UNVERIFIED", "blocker", "unknown",
                                 "Effective SSH access is not verified; do not change SSH or firewall policy.",
                                 ["security.ssh_config", "network.sockets_tcp", "network.sockets_tcp6"]))
    else:
        ports = ssh_config.get("default_context_ports")
        active_ports = {row.get("port") for row in tcp4 + tcp6}
        if not isinstance(ports, list) or not ports or any(type(p) is not int for p in ports):
            findings.append(_finding("SSH_ACCESS_UNVERIFIED", "blocker", "unknown",
                                     "SSH configuration ports cannot be verified.",
                                     ["security.ssh_config"]))
        elif not any(port in active_ports for port in ports):
            findings.append(_finding("SSH_PORT_NOT_OBSERVED", "blocker", "unknown",
                                     "No listener matched default-context SSH ports; socket activation or alternate configuration is possible.",
                                     ["security.ssh_config", "network.sockets_tcp", "network.sockets_tcp6"]))
        else:
            findings.append(_finding("SSH_LISTENER_HINT", "caution", "detected",
                                     "Configured SSH port is listening; process identity and access remain unverified.",
                                     ["security.ssh_config", "network.sockets_tcp", "network.sockets_tcp6"]))
    if _value(security, "ufw") is None:
        findings.append(_finding("FIREWALL_STATE_UNKNOWN", "blocker", "unknown",
                                 "UFW status is unavailable; other firewall mechanisms may exist.",
                                 ["security.ufw"]))
    else:
        findings.append(_finding("FIREWALL_UFW_OBSERVED", "info", "detected",
                                 "UFW status was retrieved; this does not verify effective kernel firewall rules.",
                                 ["security.ufw"]))
    return findings


def assess_compatibility(inventory: dict[str, Any], environment: dict[str, Any],
                         network: dict[str, Any], services: dict[str, Any],
                         security: dict[str, Any]) -> dict[str, Any]:
    """Assess validated collector envelopes without changing or probing the host."""
    for section in (inventory, environment, network, services, security):
        _observations(section)
        if section.get("schema_version") != SCHEMA_VERSION:
            raise ValueError("Incompatible collector schema")
    target = _target(inventory)
    findings = _network_findings(network)
    findings.extend(_package_findings(services))
    findings.extend(_security_findings(security, network))
    if _value(environment, "mounts") is None:
        findings.append(_finding("MOUNTS_UNKNOWN", "caution", "unknown",
                                 "Filesystem mount options are not available.",
                                 ["environment.mounts"]))
    if target["state"] != "supported":
        findings.append(_finding("TARGET_NOT_VERIFIED", "blocker", target["state"],
                                 "Only a verified Ubuntu Server 22.04 target is supported in this phase.",
                                 ["inventory.distribution", "inventory.version"]))
    blockers = [item["code"] for item in findings if item["severity"] == "blocker"]
    return {"schema_version": SCHEMA_VERSION, "collected_at": utc_now(),
            "target": target, "readiness": "review_required" if blockers else "assessment_only",
            "blockers": blockers, "findings": sorted(findings, key=lambda item: item["code"]),
            "policy": "Informational only; never authorizes automated changes."}


def collect_compatibility() -> dict[str, Any]:
    """Run existing read-only collectors and conservatively assess their data."""
    return assess_compatibility(collect_inventory(), collect_environment(), collect_network(),
                                collect_services_packages(), collect_security())
