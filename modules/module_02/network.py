"""Read-only network observations using bounded iproute2 queries.

No guessed addresses, routes or ports. Any failed source is recorded explicitly.
"""

from __future__ import annotations

import ipaddress
import json
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from .contracts import SCHEMA_VERSION, field, utc_now

_MAX_BYTES = 2_000_000
_MAX_ENTRIES = 20000
_TIMEOUT = 5
_COMMANDS = {"addresses": ("-j", "address", "show"),
             "routes4": ("-j", "-4", "route", "show", "table", "main"),
             "routes6": ("-j", "-6", "route", "show", "table", "main")}
_PROTO_FILES = (("tcp", "tcp"), ("tcp6", "tcp6"),
                ("udp", "udp"), ("udp6", "udp6"))


def _run_ip(args: tuple[str, ...]) -> Any:
    """Execute only a fixed iproute2 query and parse bounded JSON output."""
    executable = shutil.which("ip")
    if executable is None:
        raise FileNotFoundError("iproute2 command unavailable")
    with tempfile.TemporaryFile() as output:
        proc = subprocess.run((executable, *args), stdout=output,
                              stderr=subprocess.DEVNULL, timeout=_TIMEOUT, check=False)
        if proc.returncode != 0:
            raise OSError("iproute2 query failed")
        output.seek(0)
        raw = output.read(_MAX_BYTES + 1)
    if len(raw) > _MAX_BYTES:
        raise ValueError("iproute2 response too large")
    return json.loads(raw.decode("utf-8"))


def parse_addresses(value: Any) -> list[dict[str, Any]]:
    """Validate interface and IPv4/IPv6 address records."""
    if not isinstance(value, list) or len(value) > _MAX_ENTRIES:
        raise ValueError("Invalid interfaces")
    result: list[dict[str, Any]] = []
    for entry in value:
        if not isinstance(entry, dict) or not isinstance(entry.get("ifname"), str):
            raise ValueError("Invalid interface")
        infos = entry.get("addr_info", [])
        if not isinstance(infos, list) or len(infos) > _MAX_ENTRIES:
            raise ValueError("Invalid addresses")
        addresses = []
        for info in infos:
            if not isinstance(info, dict):
                raise ValueError("Invalid address")
            family, local, prefix = (info.get("family"), info.get("local"),
                                     info.get("prefixlen"))
            if family not in ("inet", "inet6") or not isinstance(local, str):
                raise ValueError("Invalid address family")
            if type(prefix) is not int:
                raise ValueError("Invalid prefix")
            network = ipaddress.ip_interface(f"{local}/{prefix}")
            if network.version != (4 if family == "inet" else 6):
                raise ValueError("Address family mismatch")
            addresses.append({"family": family, "address": str(network.ip),
                              "prefixlen": prefix})
        result.append({"name": entry["ifname"], "state": entry.get("operstate"),
                       "addresses": addresses})
    return result


def parse_routes(value: Any, family: int) -> list[dict[str, Any]]:
    """Validate main routing-table entries, preserving explicit gateway absence."""
    if family not in (4, 6) or not isinstance(value, list) or len(value) > _MAX_ENTRIES:
        raise ValueError("Invalid route collection")
    result = []
    for entry in value:
        if not isinstance(entry, dict):
            raise ValueError("Invalid route")
        destination = entry.get("dst", "default")
        if not isinstance(destination, str):
            raise ValueError("Invalid route destination")
        if destination != "default":
            if ipaddress.ip_network(destination, strict=False).version != family:
                raise ValueError("Route family mismatch")
        gateway = entry.get("gateway")
        if gateway is not None:
            if not isinstance(gateway, str) or ipaddress.ip_address(gateway).version != family:
                raise ValueError("Route gateway mismatch")
        device = entry.get("dev")
        if device is not None and not isinstance(device, str):
            raise ValueError("Invalid route device")
        result.append({"destination": destination, "gateway": gateway, "device": device})
    return result


def parse_proc_sockets(text: str, protocol: str) -> list[dict[str, Any]]:
    """Decode Linux /proc/net sockets, retaining TCP LISTEN and UDP bound sockets.

    UDP has no LISTEN state; included records represent bound UDP sockets,
    not proof that a process accepts requests on the network.
    """
    if protocol not in {name for name, _ in _PROTO_FILES}:
        raise ValueError("Unsupported socket protocol")
    lines = text.splitlines()
    if not lines or "local_address" not in lines[0]:
        raise ValueError("Invalid proc socket header")
    if len(lines) > _MAX_ENTRIES + 1:
        raise ValueError("Too many sockets")
    result = []
    for line in lines[1:]:
        fields = line.split()
        if len(fields) < 4:
            raise ValueError("Invalid proc socket row")
        local, state = fields[1], fields[3]
        if protocol.startswith("tcp") and state != "0A":
            continue
        if protocol.startswith("udp") and state != "07":
            continue
        raw_ip, separator, raw_port = local.partition(":")
        expected = 32 if protocol.endswith("6") else 8
        if not separator or len(raw_ip) != expected or len(raw_port) != 4:
            raise ValueError("Invalid socket address")
        packed = bytes.fromhex(raw_ip)
        address_bytes = b"".join(packed[i:i + 4][::-1]
                                 for i in range(0, len(packed), 4))
        address = str(ipaddress.ip_address(address_bytes))
        port = int(raw_port, 16)
        if not 0 <= port <= 65535:
            raise ValueError("Invalid port")
        result.append({"protocol": protocol, "address": address, "port": port,
                       "state": "listen" if protocol.startswith("tcp") else "bound"})
    return result


def _observation(callback: Any, source: str, collector: str) -> dict[str, Any]:
    try:
        return field(callback(), "collected", source, collector)
    except (FileNotFoundError, subprocess.TimeoutExpired) as error:
        status = "unavailable" if isinstance(error, FileNotFoundError) else "error"
    except PermissionError:
        status = "permission_denied"
    except (OSError, ValueError, TypeError, UnicodeError, json.JSONDecodeError):
        status = "error"
    return field(None, status, source, collector, "Source could not be verified")


def _read_socket_file(path: Path, protocol: str) -> list[dict[str, Any]]:
    with path.open("rb") as stream:
        raw = stream.read(_MAX_BYTES + 1)
    if len(raw) > _MAX_BYTES:
        raise ValueError("Socket source too large")
    return parse_proc_sockets(raw.decode("ascii"), protocol)


def collect_network(proc_root: Path = Path("/proc")) -> dict[str, Any]:
    """Collect independent network observations, preserving partial failures."""
    if not isinstance(proc_root, Path):
        raise TypeError("proc_root must be Path")
    observations = {
        "interfaces": _observation(lambda: parse_addresses(_run_ip(_COMMANDS["addresses"])),
                                   "ip -j address show", "network"),
        "routes4": _observation(lambda: parse_routes(_run_ip(_COMMANDS["routes4"]), 4),
                                "ip -j -4 route show table main", "network"),
        "routes6": _observation(lambda: parse_routes(_run_ip(_COMMANDS["routes6"]), 6),
                                "ip -j -6 route show table main", "network"),
    }
    for protocol, filename in _PROTO_FILES:
        path = proc_root / "net" / filename
        observations[f"sockets_{protocol}"] = _observation(
            lambda path=path, protocol=protocol: _read_socket_file(path, protocol),
            str(path), "network")
    return {"schema_version": SCHEMA_VERSION, "collected_at": utc_now(),
            "observations": observations,
            "complete": all(item["status"] == "collected"
                            for item in observations.values())}
