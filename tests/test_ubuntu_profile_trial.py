"""Protect original data and reject drift in the disposable profile experiment."""

import importlib.util
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location(
    "profile_trial", Path(__file__).parents[1] / "lab/ubuntu_profile_trial.py"
)
trial = importlib.util.module_from_spec(spec)
spec.loader.exec_module(trial)


def test_file_cycle_and_drift(tmp_path, monkeypatch):
    target = tmp_path / "config"
    target.write_text("ORIGINAL\n")
    target.chmod(0o640)
    monkeypatch.setattr(trial, "STATE", tmp_path / "state")
    monkeypatch.setattr(trial, "STEPS", {"test": {str(target): "MANAGED\n"}})
    monkeypatch.setattr(trial.os, "fchown", lambda *a: None)
    trial.execute("test")
    trial.execute("test")
    assert target.read_text() == "MANAGED\n"
    assert target.stat().st_mode & 0o777 == 0o640
    target.write_text("OTHER\n")
    with pytest.raises(ValueError, match="drift"):
        trial.execute("test", rollback=True)
    assert target.read_text() == "OTHER\n"
    target.write_text("MANAGED\n")
    trial.execute("test", rollback=True)
    assert target.read_text() == "ORIGINAL\n"


def test_new_file_recovery(tmp_path, monkeypatch):
    target = tmp_path / "new"
    monkeypatch.setattr(trial, "STATE", tmp_path / "state")
    monkeypatch.setattr(trial, "STEPS", {"test": {str(target): "MANAGED\n"}})
    monkeypatch.setattr(trial.os, "fchown", lambda *a: None)
    trial.execute("test")
    trial.execute("test", rollback=True)
    trial.execute("test", rollback=True)
    assert not target.exists()


def test_missing_debian_config_directory_roundtrip(tmp_path, monkeypatch):
    target = tmp_path / "security/pwquality.conf.d/profile.conf"
    monkeypatch.setattr(trial, "STATE", tmp_path / "state")
    monkeypatch.setattr(trial, "STEPS", {"test": {str(target): "minlen = 14\n"}})
    monkeypatch.setattr(trial.os, "fchown", lambda *args: None)
    trial.execute("test")
    assert target.parent.stat().st_mode & 0o777 == 0o755
    trial.execute("test", rollback=True)
    assert not (tmp_path / "security").exists()
    trial.execute("test", rollback=True)


def test_recovery_keeps_foreign_files_in_new_directory(tmp_path, monkeypatch):
    target = tmp_path / "new/config"
    monkeypatch.setattr(trial, "STATE", tmp_path / "state")
    monkeypatch.setattr(trial, "STEPS", {"test": {str(target): "managed\n"}})
    monkeypatch.setattr(trial.os, "fchown", lambda *args: None)
    trial.execute("test")
    foreign = target.parent / "operator.conf"
    foreign.write_text("KEEP")
    trial.execute("test", rollback=True)
    assert foreign.read_text() == "KEEP"
    assert not target.exists()


def test_edit_preserves_yescrypt_and_unrelated_lines():
    before = b"ENCRYPT_METHOD YESCRYPT\nPASS_MIN_DAYS 0\n# operator note\n"
    after = trial.content(before, {"PASS_MIN_DAYS": "1"})
    assert after == b"ENCRYPT_METHOD YESCRYPT\n# operator note\nPASS_MIN_DAYS 1\n"


def test_symlink_refused(tmp_path, monkeypatch):
    original = tmp_path / "original"
    original.write_text("KEEP")
    target = tmp_path / "link"
    target.symlink_to(original)
    monkeypatch.setattr(trial, "STATE", tmp_path / "state")
    monkeypatch.setattr(trial, "STEPS", {"test": {str(target): "MANAGED"}})
    with pytest.raises(ValueError, match="Symlink"):
        trial.execute("test")
    assert original.read_text() == "KEEP"


def test_shared_file_requires_reverse_order(tmp_path, monkeypatch):
    target = tmp_path / "config"
    target.write_text("ORIGINAL")
    monkeypatch.setattr(trial, "STATE", tmp_path / "state")
    monkeypatch.setattr(
        trial, "STEPS", {"a": {str(target): "FIRST"}, "b": {str(target): "SECOND"}}
    )
    monkeypatch.setattr(trial.os, "fchown", lambda *a: None)
    trial.execute("a")
    trial.execute("b")
    with pytest.raises(ValueError, match="drift"):
        trial.execute("a", rollback=True)
    trial.execute("b", rollback=True)
    trial.execute("a", rollback=True)
    assert target.read_text() == "ORIGINAL"
