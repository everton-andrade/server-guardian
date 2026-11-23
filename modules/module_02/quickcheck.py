"""Dependency-free smoke checks; never change system configuration."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path
from typing import Callable

from .compatibility import assess_compatibility
from .consolidated import collect_consolidated
from .evidence import evidence_descriptor
from .comparison import compare_manifests
from .environment import collect_environment, parse_cpu_count, parse_memory_kib
from .inventory import collect_inventory
from .network import collect_network, parse_addresses, parse_proc_sockets
from .snapshot import collect_manifest
from .security import collect_security, parse_sshd_config, parse_ufw_status
from .services_packages import (collect_services_packages, parse_packages,
                                parse_runtime_units, parse_unit_files)


def _parsers() -> None:
    assert parse_cpu_count("processor : 0\nprocessor : 1\n") == 2
    assert parse_memory_kib("MemTotal: 8192 kB\n") == 8192


def _fixture() -> None:
    with tempfile.TemporaryDirectory(prefix="sg02-smoke-") as temporary:
        root = Path(temporary)
        release = root / "os-release"
        release.write_text('ID=ubuntu\nVERSION_ID="22.04"\nVERSION_CODENAME=jammy\n')
        inventory = collect_inventory(release)
        assert inventory["supported_target"]
        assert inventory["observations"]["distribution"]["value"] == "ubuntu"
        release.unlink()
        (root / "keep").write_text("untouched")
        before = collect_manifest(root)
        (root / "added").write_text("created")
        (root / "keep").write_text("modified")
        after = collect_manifest(root)
        changes = compare_manifests(before, after)["changes"]
        assert changes["created"] == ["added"]
        assert changes["modified"] == ["keep"]


def _environment() -> None:
    result = collect_environment()
    assert "cpu_logical_count" in result["observations"]
    assert "memory_total_kib" in result["observations"]
    assert "mounts" in result["observations"]
    assert "virtualization" in result["observations"]
    json.dumps(result)


def _network() -> None:
    assert parse_addresses([{"ifname": "lo", "addr_info": [
        {"family": "inet", "local": "127.0.0.1", "prefixlen": 8}]}])[0]["name"] == "lo"
    assert parse_proc_sockets(
        "sl local_address rem_address st\n"
        "0: 0100007F:0016 00000000:0000 0A 0 0 0\n", "tcp")[0]["port"] == 22
    result = collect_network()
    assert "interfaces" in result["observations"]
    assert "sockets_tcp" in result["observations"]
    json.dumps(result)


def _services_packages() -> None:
    assert parse_unit_files("ssh.service enabled enabled\n")[0]["unit_file_state"] == "enabled"
    assert parse_runtime_units("ssh.service loaded active running OpenSSH server\n")[0]["active"] == "active"
    assert parse_packages("openssh-server\t1:9.6\tamd64\tii \n")[0]["name"] == "openssh-server"
    result = collect_services_packages()
    assert "installed_packages" in result["observations"]
    json.dumps(result)


def _security() -> None:
    assert parse_ufw_status("Status: active\n", 0) == "active"
    assert parse_sshd_config("port 2222\n", 0)["default_context_ports"] == [2222]
    result = collect_security()
    assert "ssh_service" in result["observations"]
    assert "available_executables" in result["observations"]
    json.dumps(result)



def _compatibility() -> None:
    def section(values: dict[str, object]) -> dict[str, object]:
        from .contracts import SCHEMA_VERSION, field
        return {"schema_version": SCHEMA_VERSION, "observations": {
            key: field(value, "collected", "fixture", "quickcheck")
            for key, value in values.items()}}
    result = assess_compatibility(
        section({"distribution": "ubuntu", "version": "22.04"}),
        section({"mounts": []}),
        section({"interfaces": [], "routes4": [], "routes6": [],
                 "sockets_tcp": [], "sockets_tcp6": []}),
        section({"installed_packages": []}),
        section({"ssh_config": {"default_context_ports": [22]}, "ufw": "inactive"}),
    )
    assert "SSH_PORT_NOT_OBSERVED" in result["blockers"]
    assert result["target"]["state"] == "supported"
    json.dumps(result)

def _consolidated() -> None:
    report = collect_consolidated()
    assert set(report["sections"]) == {"inventory", "environment", "network", "services", "security"}
    assert evidence_descriptor(report)["signature_status"] == "unsigned"
    json.dumps(report)


def main() -> int:
    checks: tuple[tuple[str, Callable[[], None]], ...] = (
        ("parsers", _parsers),
        ("safe_fixture_comparison", _fixture),
        ("read_only_environment", _environment),
        ("read_only_network", _network),
        ("read_only_services_packages", _services_packages),
        ("read_only_security", _security),
        ("compatibility_guards", _compatibility),
        ("consolidated_evidence", _consolidated),
    )
    failures = 0
    for name, check in checks:
        try:
            check()
        except (AssertionError, OSError, ValueError, TypeError) as error:
            failures += 1
            print(f"FAIL {name}: {type(error).__name__}: {error}")
        else:
            print(f"PASS {name}")
    print(f"SG02_RESULT={'PASS' if not failures else 'FAIL'} "
          f"checks={len(checks) - failures}/{len(checks)}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
