"""Conservative, descriptive sysctl checks. No mutation interface."""
from __future__ import annotations

from dataclasses import dataclass, replace
import json
from pathlib import Path


@dataclass(frozen=True)
class Control:
    control_id: str
    key: str
    desired: str
    description: str
    rationale: str
    risk: str
    requirement: str = "general"
    supported_distributions: tuple[str, ...] = ("ubuntu", "debian")
    executable: bool = False


def declared(control_id):
    path = Path(__file__).resolve().parents[3] / "controls" / (control_id + ".json")
    value = json.loads(path.read_text())
    return Control(value["control_id"], value["parameter"], str(value["desired"]),
                   value["description"], value["rationale"], value["risk"],
                   supported_distributions=tuple(value["supported_distributions"]), executable=True)


CONTROLS: tuple[Control, ...] = (
    Control("SG-03-KPTR", "kernel.kptr_restrict", "2", "Restrict kernel pointer exposure", "Reduce kernel address disclosure", "low"),
    declared("SG-03-DMESG"),
    Control("SG-03-PTRACE", "kernel.yama.ptrace_scope", "1", "Restrict ptrace attachments", "Reduce cross-process inspection", "medium", "ptrace"),
    Control("SG-03-IPV4-REDIRECTS", "net.ipv4.conf.all.accept_redirects", "0", "Reject IPv4 ICMP redirects", "Reduce malicious route manipulation", "medium", "routing"),
    Control("SG-03-IPV4-SOURCE", "net.ipv4.conf.all.accept_source_route", "0", "Reject IPv4 source routing", "Reduce source-route abuse", "medium", "routing"),
    Control("SG-03-IPV4-RPFILTER", "net.ipv4.conf.all.rp_filter", "1", "Validate IPv4 reverse paths", "Reduce spoofing on simple symmetric networks", "high", "symmetric_routing"),
    Control("SG-03-IPV4-FWD", "net.ipv4.ip_forward", "0", "Restrict IPv4 forwarding", "Avoid unintended routing", "high", "not_gateway"),
    Control("SG-03-IPV6-REDIRECTS", "net.ipv6.conf.all.accept_redirects", "0", "Reject IPv6 redirects", "Reduce malicious route manipulation", "medium", "ipv6_routing"),
    Control("SG-03-IPV6-FWD", "net.ipv6.conf.all.forwarding", "0", "Restrict IPv6 forwarding", "Avoid unintended routing", "high", "not_gateway_ipv6"),
)


def approved(control):
    """Share approved metadata without adding entries to the legacy read protocol."""
    path = Path(__file__).resolve().parents[3]/"controls"/(control.control_id+".json")
    if not path.is_file():
        return control
    current = declared(control.control_id)
    if current.key != control.key:
        raise ValueError("Declared resource differs from legacy diagnostic contract")
    return replace(current, requirement=control.requirement)


CONTROLS = tuple(approved(control) for control in CONTROLS)
