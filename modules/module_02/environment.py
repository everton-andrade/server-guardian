"""Read-only, bounded Linux execution-environment observations.

Collectors intentionally avoid shell commands and privileged interfaces.
Unknown values are not interpreted as evidence that a resource is absent.
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

from .contracts import SCHEMA_VERSION, field, utc_now

_MAX_SOURCE = 1024 * 1024
_MAX_MOUNTS = 10000
_INT = re.compile(r"^[0-9]+$")


def _read_text(path: Path, limit: int = _MAX_SOURCE) -> str:
    """Read a bounded regular kernel pseudo-file without symlink traversal."""
    if limit < 1:
        raise ValueError("Invalid read limit")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    fd = os.open(path, flags)
    try:
        with os.fdopen(os.dup(fd), "rb") as stream:
            raw = stream.read(limit + 1)
        if len(raw) > limit:
            raise ValueError("Source exceeds read limit")
        return raw.decode("utf-8")
    finally:
        os.close(fd)


def _observe(path: Path, name: str, parser: Any) -> dict[str, Any]:
    try:
        value = parser(_read_text(path))
        if value is None:
            return field(None, "unavailable", str(path), name, "No reliable value")
        return field(value, "collected", str(path), name)
    except PermissionError:
        return field(None, "permission_denied", str(path), name, "Access denied")
    except FileNotFoundError:
        return field(None, "unavailable", str(path), name, "Source not present")
    except (OSError, ValueError, UnicodeError):
        return field(None, "error", str(path), name, "Unable to read or parse source")


def parse_cpu_count(text: str) -> int | None:
    """Count unique logical processors without assuming sequential identifiers."""
    ids: set[int] = set()
    for line in text.splitlines():
        key, sep, value = line.partition(":")
        if sep and key.strip() == "processor":
            token = value.strip()
            if not _INT.fullmatch(token):
                raise ValueError("Invalid processor id")
            ids.add(int(token))
    return len(ids) if ids else None


def parse_memory_kib(text: str) -> int | None:
    """Parse MemTotal from /proc/meminfo; reject ambiguity and invalid units."""
    found: int | None = None
    for line in text.splitlines():
        key, sep, value = line.partition(":")
        if not sep or key != "MemTotal":
            continue
        if found is not None:
            raise ValueError("Duplicate MemTotal")
        parts = value.split()
        if len(parts) != 2 or parts[1] != "kB" or not _INT.fullmatch(parts[0]):
            raise ValueError("Invalid MemTotal")
        found = int(parts[0])
        if found <= 0:
            raise ValueError("Invalid memory size")
    return found


def _unescape_mount(value: str) -> str:
    """Decode mountinfo's documented octal escape sequences."""
    return re.sub(r"\\(040|011|012|134)", lambda match: chr(int(match[1], 8)), value)


def parse_mountinfo(text: str) -> list[dict[str, str]]:
    """Extract bounded mount facts, rejecting malformed records."""
    mounts: list[dict[str, str]] = []
    for line in text.splitlines():
        lhs, delimiter, rhs = line.partition(" - ")
        left, right = lhs.split(), rhs.split()
        if not delimiter or len(left) < 6 or len(right) < 3:
            raise ValueError("Malformed mountinfo line")
        mounts.append({"mount_point": _unescape_mount(left[4]),
                       "filesystem": right[0], "source": _unescape_mount(right[1]),
                       "options": left[5]})
        if len(mounts) > _MAX_MOUNTS:
            raise ValueError("Too many mounts")
    return mounts


def _parse_product(text: str) -> str | None:
    value = text.strip().strip("\x00")
    if not value or len(value) > 256:
        return None
    return value


def _virtualization_kind(product: dict[str, Any]) -> dict[str, Any]:
    """Report a virtualization hint, never a definitive bare-metal assertion."""
    if product["status"] != "collected":
        return field(None, "unavailable", product["source"], "virtualization",
                     "Product identification unavailable")
    value = str(product["value"]).lower()
    signatures = (("kvm", "kvm"), ("qemu", "qemu"),
                  ("vmware", "vmware"), ("virtualbox", "virtualbox"),
                  ("hyper-v", "hyperv"), ("virtual machine", "hyperv"),
                  ("xen", "xen"), ("bochs", "bochs"))
    for token, kind in signatures:
        if token in value:
            return field({"kind": kind, "evidence": "dmi_product_name"},
                         "collected", product["source"], "virtualization")
    return field(None, "unavailable", product["source"], "virtualization",
                 "DMI product name is not conclusive")


def collect_environment(proc_root: Path = Path("/proc"),
                        sys_root: Path = Path("/sys")) -> dict[str, Any]:
    """Collect CPU, RAM, mount information and conservative DMI VM hints."""
    if not isinstance(proc_root, Path) or not isinstance(sys_root, Path):
        raise TypeError("Roots must be pathlib.Path objects")
    observations = {
        "cpu_logical_count": _observe(proc_root / "cpuinfo", "hardware", parse_cpu_count),
        "memory_total_kib": _observe(proc_root / "meminfo", "hardware", parse_memory_kib),
        "mounts": _observe(proc_root / "self" / "mountinfo", "storage", parse_mountinfo),
    }
    product = _observe(sys_root / "class" / "dmi" / "id" / "product_name",
                       "virtualization", _parse_product)
    observations["virtualization"] = _virtualization_kind(product)
    return {"schema_version": SCHEMA_VERSION, "collected_at": utc_now(),
            "observations": observations,
            "complete": all(item["status"] == "collected"
                            for item in observations.values())}
