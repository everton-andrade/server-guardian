"""Contract, inventory and file-integrity regression tests."""

from __future__ import annotations

from pathlib import Path

import pytest

from modules.module_02.comparison import compare_manifests
from modules.module_02.contracts import field
from modules.module_02.inventory import collect_inventory, parse_os_release
from modules.module_02.snapshot import collect_manifest


def test_parse_release() -> None:
    assert parse_os_release('ID=ubuntu\nVERSION_ID="22.04"\nVERSION_CODENAME=jammy\n')["VERSION_ID"] == "22.04"


def test_duplicate_rejected() -> None:
    with pytest.raises(ValueError):
        parse_os_release("ID=ubuntu\nID=debian\n")


def test_inventory_known_os(tmp_path: Path) -> None:
    release = tmp_path / "os-release"
    release.write_text('ID=ubuntu\nVERSION_ID="22.04"\nVERSION_CODENAME=jammy\n')
    result = collect_inventory(release)
    assert result["supported_target"] is True
    assert result["observations"]["distribution"]["value"] == "ubuntu"


def test_unsupported_target(tmp_path: Path) -> None:
    release = tmp_path / "os-release"
    release.write_text('ID=debian\nVERSION_ID="12"\n')
    assert collect_inventory(release)["supported_target"] is False


def test_missing_release_is_not_invented(tmp_path: Path) -> None:
    result = collect_inventory(tmp_path / "absent")
    assert result["observations"]["distribution"]["status"] == "error"
    assert result["observations"]["distribution"]["value"] is None


def test_invalid_field() -> None:
    with pytest.raises(ValueError):
        field("ubuntu", "error", "source", "collector")


def test_snapshot_diff(tmp_path: Path) -> None:
    (tmp_path / "a").write_text("before")
    (tmp_path / "keep").write_text("same")
    before = collect_manifest(tmp_path)
    (tmp_path / "a").write_text("after")
    (tmp_path / "b").write_text("new")
    after = collect_manifest(tmp_path)
    result = compare_manifests(before, after)
    assert result["changes"]["modified"] == ["a"]
    assert result["changes"]["created"] == ["b"]
    assert result["changes"]["unchanged"] == ["keep"]


def test_symlink_not_followed(tmp_path: Path) -> None:
    outside = tmp_path.parent / "outside-secret"
    outside.write_text("secret")
    try:
        (tmp_path / "link").symlink_to(outside)
        result = collect_manifest(tmp_path)
        assert result["records"]["link"]["kind"] == "symlink"
        assert result["records"]["link"]["sha256"] is None
    finally:
        outside.unlink()


def test_oversized_is_indeterminate(tmp_path: Path) -> None:
    (tmp_path / "large").write_text("12345678")
    first = collect_manifest(tmp_path, max_file_bytes=4)
    second = collect_manifest(tmp_path, max_file_bytes=4)
    assert compare_manifests(first, second)["changes"]["indeterminate"] == ["large"]


def test_truncation_not_complete(tmp_path: Path) -> None:
    (tmp_path / "a").touch()
    (tmp_path / "b").touch()
    assert collect_manifest(tmp_path, max_files=1)["complete"] is False


def test_invalid_limits(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        collect_manifest(tmp_path, max_files=0)


def test_nonexistent_root(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        collect_manifest(tmp_path / "absent")


def test_oversized_snapshot_is_incomplete(tmp_path: Path) -> None:
    (tmp_path / "large").write_text("12345678")
    assert collect_manifest(tmp_path, max_file_bytes=4)["complete"] is False
