"""P3D regression: Debian/Ubuntu os-release symlink restrictions."""
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from sg00_lynis_inspection import os_release


def test_regular_file(tmp_path: Path) -> None:
    path = tmp_path / "os-release"
    path.write_text("ID=ubuntu\nVERSION_ID=22.04\n", encoding="utf-8")
    assert os_release(path) == {"distribution": "ubuntu", "version": "22.04"}


def test_trusted_symlink(tmp_path: Path) -> None:
    target = tmp_path / "usr" / "lib" / "os-release"
    target.parent.mkdir(parents=True)
    target.write_text("ID=debian\nVERSION_ID=12\n", encoding="utf-8")
    link = tmp_path / "etc" / "os-release"
    link.parent.mkdir()
    link.symlink_to(target)
    assert os_release(link, trusted_link_target=target) == {
        "distribution": "debian", "version": "12"
    }


def test_untrusted_symlink_rejected(tmp_path: Path) -> None:
    target = tmp_path / "other"
    target.write_text("ID=ubuntu\nVERSION_ID=22.04\n", encoding="utf-8")
    link = tmp_path / "os-release"
    link.symlink_to(target)
    with pytest.raises(ValueError, match="Untrusted"):
        os_release(link)


def test_too_large_rejected(tmp_path: Path) -> None:
    path = tmp_path / "os-release"
    path.write_bytes(b"ID=ubuntu\nVERSION_ID=22.04\n" + b" " * 20000)
    with pytest.raises(ValueError, match="Invalid"):
        os_release(path)


def test_duplicate_id_rejected(tmp_path: Path) -> None:
    path = tmp_path / "os-release"
    path.write_text("ID=ubuntu\nID=debian\nVERSION_ID=22.04\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Ambiguous"):
        os_release(path)
