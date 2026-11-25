"""Fail-closed edits for the known generic/ubuntu2204 Vagrant base box.

Python standard library only: this runs before apt-get and pip are available.
This file is NOT intended for arbitrary customer netplan installations.
"""

from __future__ import annotations

import argparse
import os
import re
import tempfile
from pathlib import Path


class UnsupportedConfiguration(ValueError):
    """Existing configuration does not match the known disposable image."""


EXPECTED_LEGACY_DNS = frozenset(
    {"4.2.2.1", "4.2.2.2", "208.67.220.220"}
)
NAMESERVERS_BLOCK = re.compile(
    r"(?m)^ {6}nameservers:[ ]*\n"
    r" {8}addresses:[ ]*\[([^\]\n]+)\][ ]*\n"
)


def validate_netplan_layout(source: str) -> None:
    """Require the single-interface, DHCP-only generic Vagrant fixture."""
    if "\t" in source:
        raise UnsupportedConfiguration("Tabs are not accepted in netplan YAML")
    interfaces = re.findall(r"(?m)^ {4}([\w-]+):[ ]*$", source)
    if interfaces != ["eth0"] or "      dhcp4: true" not in source:
        raise UnsupportedConfiguration("Unexpected eth0/DHCP netplan layout")


def remove_legacy_netplan_dns(source: str) -> str:
    """Remove only the known eth0 static DNS stanza; preserve DHCP/routes."""
    validate_netplan_layout(source)
    matches = list(NAMESERVERS_BLOCK.finditer(source))
    if not matches:
        if "nameservers:" in source:
            raise UnsupportedConfiguration("Unknown netplan nameservers format")
        return source
    if len(matches) != 1 or source.count("nameservers:") != 1:
        raise UnsupportedConfiguration("Multiple netplan DNS declarations")
    current = frozenset(
        item.strip() for item in matches[0].group(1).split(",")
    )
    if current != EXPECTED_LEGACY_DNS:
        raise UnsupportedConfiguration("Unexpected static DNS: edit manually")
    match = matches[0]
    return source[:match.start()] + source[match.end():]


def disable_legacy_resolved_dns(source: str) -> str:
    """Comment active DNS= under [Resolve], preserving all other settings."""
    if "[Resolve]" not in source:
        raise UnsupportedConfiguration("Missing [Resolve] section")
    output: list[str] = []
    active_section = ""
    for line in source.splitlines(keepends=True):
        stripped = line.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            active_section = stripped
        if re.match(r"^\s*DNS=", line) and active_section == "[Resolve]":
            if line.split("=", maxsplit=1)[1].strip():
                output.append("# SG-LAB v0.2: disabled legacy DNS\n")
                continue
        output.append(line)
    return "".join(output)


def atomic_write_if_changed(path: Path, content: str) -> bool:
    """Replace a file only when needed; preserve owner and original mode."""
    current = path.read_text(encoding="utf-8")
    if current == content:
        return False
    metadata = path.stat()
    fd, tmp_name = tempfile.mkstemp(prefix=".sg-lab-", dir=path.parent)
    temp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temp_path, metadata.st_mode & 0o777)
        os.chown(temp_path, metadata.st_uid, metadata.st_gid)
        os.replace(temp_path, path)
    finally:
        temp_path.unlink(missing_ok=True)
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kind", choices=("netplan", "resolved"))
    parser.add_argument("path", type=Path)
    parser.add_argument("--check-only", action="store_true")
    arguments = parser.parse_args()
    try:
        current = arguments.path.read_text(encoding="utf-8")
        if arguments.kind == "netplan":
            updated = remove_legacy_netplan_dns(current)
        else:
            updated = disable_legacy_resolved_dns(current)
        if arguments.check_only:
            changed = current != updated
        else:
            changed = atomic_write_if_changed(arguments.path, updated)
    except (OSError, UnicodeError, UnsupportedConfiguration) as exc:
        parser.exit(2, f"[config-edit] ERROR: {exc}\n")
    print("changed" if changed else "unchanged")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
