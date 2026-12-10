"""Regression tests for safe exact-path evidence transfer."""
from pathlib import Path

import pytest

from modules.module_02.signed_homologation import _command, _save, ARTIFACTS


def test_never_overwrite(tmp_path: Path):
    output = tmp_path / "signed.json"
    _save(output, b"first")
    with pytest.raises(FileExistsError):
        _save(output, b"second")
    assert output.read_bytes() == b"first"


def test_empty_rejected(tmp_path: Path):
    with pytest.raises(ValueError):
        _save(tmp_path / "x", b"")


def test_fixed_artifact_paths(tmp_path: Path):
    paths = {key: tmp_path / filename for key, filename in ARTIFACTS.items()}
    command = _command("verify-signed", paths, tmp_path / "signed.json", "id")
    assert command.count("--signed-envelope") == 1
    assert "verify-signed" in command
    assert len([arg for arg in command if arg.startswith("--")]) == 7
