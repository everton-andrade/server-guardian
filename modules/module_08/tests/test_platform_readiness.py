"""Focused tests of SG08 read-only platform preflight."""
from __future__ import annotations

import importlib.metadata
from pathlib import Path

import pytest

from modules.module_08.distribution.platform_readiness import (
    check_local,
    inspect_environment,
    parse_os_release,
)


def versions(name: str) -> str:
    return {"cryptography": "46.0.7", "pydantic": "2.9.0"}[name]


@pytest.mark.parametrize("distro,release", [
    ("ubuntu", "22.04"), ("ubuntu", "24.04"),
    ("debian", "12"), ("debian", "13"),
])
def test_supported_targets(distro: str, release: str) -> None:
    raw = f'ID={distro}\nVERSION_ID="{release}"\n'.encode()
    assert inspect_environment(raw, (3, 10), versions)["ready"] is True


@pytest.mark.parametrize("distro,release", [
    ("ubuntu", "20.04"), ("debian", "11"), ("fedora", "41"),
])
def test_unsupported_targets(distro: str, release: str) -> None:
    raw = f"ID={distro}\nVERSION_ID={release}\n".encode()
    assert inspect_environment(raw, (3, 13), versions)["ready"] is False


def test_duplicate_id_rejected() -> None:
    with pytest.raises(ValueError, match="duplicate"):
        parse_os_release(b"ID=ubuntu\nID=debian\nVERSION_ID=12\n")


def test_invalid_utf8_rejected() -> None:
    with pytest.raises(ValueError, match="UTF-8"):
        parse_os_release(b"ID=\xff")


def test_oversize_rejected() -> None:
    with pytest.raises(ValueError, match="too large"):
        parse_os_release(b"X" * 8193)


def test_wrong_python_rejected() -> None:
    result = inspect_environment(b"ID=debian\nVERSION_ID=12", (3, 14), versions)
    assert result["ready"] is False


def test_missing_package_rejected() -> None:
    def missing(name: str) -> str:
        if name == "cryptography":
            raise importlib.metadata.PackageNotFoundError(name)
        return "2.9.0"
    result = inspect_environment(b"ID=debian\nVERSION_ID=12", (3, 13), missing)
    assert result["ready"] is False


def test_old_pydantic_rejected() -> None:
    def old_version(name: str) -> str:
        return "2.7.0" if name == "pydantic" else "46.0.7"
    assert inspect_environment(b"ID=debian\nVERSION_ID=12", (3, 13), old_version)["ready"] is False


def test_not_linux_rejected() -> None:
    result = inspect_environment(b"ID=ubuntu\nVERSION_ID=22.04", (3, 13), versions, "Darwin")
    assert result["ready"] is False


def test_symlink_rejected(tmp_path: Path) -> None:
    target = tmp_path / "real"
    target.write_text("ID=debian\nVERSION_ID=12")
    link = tmp_path / "link"
    link.symlink_to(target)
    assert check_local(link)["ready"] is False


def test_missing_file_rejected(tmp_path: Path) -> None:
    assert check_local(tmp_path / "not-here")["ready"] is False
