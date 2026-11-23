"""Client component archive regression and tampering tests."""
from __future__ import annotations

import json
import zipfile
from pathlib import Path

from modules.module_08.distribution.release_bundle import (
    create_bundle,
    verify_bundle,
)


def _stage(root: Path) -> Path:
    base = root / "stage"
    src = base / "modules" / "module_08"
    src.mkdir(parents=True)
    (src / "__init__.py").write_text("# SG08\n")
    return base


def test_build_and_verify(tmp_path: Path) -> None:
    stage = _stage(tmp_path)
    artifact = tmp_path / "client.zip"
    assert create_bundle(stage, artifact).passed
    assert verify_bundle(artifact).passed


def test_deterministic_output(tmp_path: Path) -> None:
    stage = _stage(tmp_path)
    a, b = tmp_path / "a.zip", tmp_path / "b.zip"
    assert create_bundle(stage, a).passed
    assert create_bundle(stage, b).passed
    assert a.read_bytes() == b.read_bytes()


def test_no_overwrite(tmp_path: Path) -> None:
    stage = _stage(tmp_path)
    artifact = tmp_path / "client.zip"
    artifact.write_bytes(b"customer evidence")
    assert not create_bundle(stage, artifact).passed
    assert artifact.read_bytes() == b"customer evidence"


def test_deny_issuer(tmp_path: Path) -> None:
    stage = _stage(tmp_path)
    (stage / "issuer.py").write_text("secret")
    assert not create_bundle(stage, tmp_path / "client.zip").passed


def test_deny_symlink(tmp_path: Path) -> None:
    stage = _stage(tmp_path)
    (stage / "modules" / "module_08" / "pointer.py").symlink_to(
        stage / "modules" / "module_08" / "__init__.py"
    )
    assert not create_bundle(stage, tmp_path / "client.zip").passed


def test_reject_tampered_member(tmp_path: Path) -> None:
    stage = _stage(tmp_path)
    artifact = tmp_path / "client.zip"
    assert create_bundle(stage, artifact).passed
    with zipfile.ZipFile(artifact) as original:
        files = {name: original.read(name) for name in original.namelist()}
    files["modules/module_08/__init__.py"] = b"modified"
    with zipfile.ZipFile(artifact, "w") as rewritten:
        for name, body in files.items():
            info = zipfile.ZipInfo(name)
            info.external_attr = 0o100644 << 16
            rewritten.writestr(info, body)
    assert not verify_bundle(artifact).passed


def test_reject_extra_file(tmp_path: Path) -> None:
    stage = _stage(tmp_path)
    artifact = tmp_path / "client.zip"
    assert create_bundle(stage, artifact).passed
    with zipfile.ZipFile(artifact, "a") as zf:
        zf.writestr("modules/module_08/extra.py", "# unlisted")
    assert not verify_bundle(artifact).passed


def test_reject_manifest_change(tmp_path: Path) -> None:
    stage = _stage(tmp_path)
    artifact = tmp_path / "client.zip"
    assert create_bundle(stage, artifact).passed
    with zipfile.ZipFile(artifact) as original:
        files = {name: original.read(name) for name in original.namelist()}
    manifest = json.loads(files["SG08-MANIFEST.json"])
    manifest["kind"] = "other"
    files["SG08-MANIFEST.json"] = json.dumps(manifest).encode()
    with zipfile.ZipFile(artifact, "w") as rewritten:
        for name, body in files.items():
            info = zipfile.ZipInfo(name)
            info.external_attr = 0o100644 << 16
            rewritten.writestr(info, body)
    assert not verify_bundle(artifact).passed


def test_reject_duplicate_filename(tmp_path: Path) -> None:
    stage = _stage(tmp_path)
    artifact = tmp_path / "client.zip"
    assert create_bundle(stage, artifact).passed
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        with zipfile.ZipFile(artifact, "a") as zf:
            zf.writestr("modules/module_08/__init__.py", "# duplicate")
    assert not verify_bundle(artifact).passed
