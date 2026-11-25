"""Permission trials must preserve inode identity and refuse unreviewed metadata."""

import importlib.util
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location(
    "report_trial", Path(__file__).parents[1] / "lab/ubuntu_report_trial.py"
)
trial = importlib.util.module_from_spec(spec)
spec.loader.exec_module(trial)


@pytest.fixture
def executor(tmp_path, monkeypatch):
    monkeypatch.setattr(trial.files.os, "fchown", lambda *a: None)
    return trial.PermissionTrial(tmp_path / "state")


def test_permission_cycle_and_foreign_mode(tmp_path, executor):
    path = tmp_path / "config"
    path.write_text("preserve content")
    path.chmod(0o644)
    executor.execute("p", {str(path): 0o640})
    executor.execute("p", {str(path): 0o640})
    path.chmod(0o600)
    with pytest.raises(ValueError, match="drift"):
        executor.execute("p", {}, rollback=True)
    path.chmod(0o640)
    executor.execute("p", {}, rollback=True)
    assert path.stat().st_mode & 0o777 == 0o644
    assert path.read_text() == "preserve content"


def test_replacement_inode_refused(tmp_path, executor):
    path = tmp_path / "config"
    path.write_text("original")
    executor.execute("p", {str(path): 0o600})
    replacement = tmp_path / "other"
    replacement.write_text("foreign")
    replacement.replace(path)
    with pytest.raises(ValueError, match="drift"):
        executor.execute("p", {}, rollback=True)
    assert path.read_text() == "foreign"


def test_symlink_refused(tmp_path, executor):
    path = tmp_path / "link"
    original = tmp_path / "original"
    original.write_text("keep")
    path.symlink_to(original)
    with pytest.raises(ValueError, match="Symlink"):
        executor.execute("p", {str(path): 0o600})


def test_xattrs_refused(tmp_path, executor, monkeypatch):
    path = tmp_path / "config"
    path.write_text("keep")
    monkeypatch.setattr(trial.os, "listxattr", lambda p: ["system.posix_acl_access"])
    with pytest.raises(ValueError, match="ACL"):
        executor.execute("p", {str(path): 0o600})


def test_shell_setting_preserves_other_policy(tmp_path):
    path = tmp_path / "default"
    path.write_text('# note\nENABLED="false"\nOTHER="keep"\n')
    result = trial.shell_setting(path, "ENABLED", "true")
    assert result == '# note\nOTHER="keep"\nENABLED="true"\n'


def test_unquoted_daily_has_same_shell_value_and_scanner_recognizes(tmp_path):
    import subprocess

    path = tmp_path / "default"
    path.write_text('# note\nCRON_CHECK="never"\nOTHER="keep"\n')
    configured = trial.shell_setting(path, "CRON_CHECK", "daily", quoted=False)
    path.write_text(configured)
    result = subprocess.run(
        ["/bin/sh", "-c", '. "$1"; printf "%s" "$CRON_CHECK"', "sh", str(path)],
        capture_output=True,
        check=True,
        text=True,
    )
    assert result.stdout == "daily"
    assert (
        next(
            l.split("=", 1)[1]
            for l in configured.splitlines()
            if l.startswith("CRON_CHECK=")
        )
        == "daily"
    )
    assert 'OTHER="keep"' in configured


def test_aide_has_one_authoritative_config():
    declarations = trial.FILE_STEPS["FINT-4315"]
    assert declarations["/etc/aide/sg-aide.conf"] == "@@include /etc/aide/aide.conf\n"
    assert (
        declarations["/etc/aide/aide.conf"]
        == trial.FILE_STEPS["FINT-4350"]["/etc/aide/sg-aide.conf"]
    )
