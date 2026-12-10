"""Native PAM policy trial must preserve foreign configuration and recovery."""

import json
import os

import pytest

from lab import rocky_password_trial as password


@pytest.fixture
def trial(tmp_path, monkeypatch):
    root = tmp_path / "guest"
    for folder in ["etc/security/pwquality.conf.d", "etc/authselect", "etc/pam.d",
                   "proc/sys/kernel/random"]:
        (root / folder).mkdir(parents=True, exist_ok=True)
    (root / "etc/security/pwquality.conf").write_text("# Native defaults\n")
    for name in ["system-auth", "password-auth", "postlogin"]:
        target = root / "etc/authselect" / name
        target.write_text("password requisite pam_pwquality.so\n")
        (root / "etc/pam.d" / name).symlink_to(target)
    (root / "etc/pam.d/passwd").write_text("password substack system-auth\n")
    (root / "etc/authselect/authselect.conf").write_text("local\n")
    (root / "proc/sys/kernel/random/boot_id").write_text("first-boot\n")
    state = tmp_path / "state"
    state.mkdir(mode=0o700)
    monkeypatch.setattr(password, "command", lambda *args: "local" if args[1] == "current" else "valid")
    return password.PasswordTrial(root, state)


def test_realistic_lifecycle_preserves_pam_and_removes_only_owned_dropin(trial):
    before = trial.watched()
    plan = trial.plan()
    assert plan["impact"]["password_changes"]
    assert not plan["impact"]["authselect_templates_changed"]
    assert not plan["impact"]["existing_passwords_modified"]
    first = trial.apply()
    assert first["status"] == trial.apply()["status"] == "verified"
    assert trial.path.read_text() == password.BODY
    (trial.root / "proc/sys/kernel/random/boot_id").write_text("second-boot\n")
    assert trial.verify()["boot_id"] == "second-boot"
    assert trial.rollback()["status"] == "restored_verified"
    assert trial.rollback()["status"] == "restored_verified"
    assert trial.watched() == before
    assert not trial.path.exists()
    assert not first["production_authorized"]


@pytest.mark.parametrize("text", ["minlen=30", "enforce_for_root", "minclass = 3", "enforcing=0"])
def test_conflicting_or_stricter_policy_requires_review(trial, text):
    (trial.root / "etc/security/pwquality.conf").write_text(text + "\n")
    with pytest.raises(ValueError, match="Existing password policy"):
        trial.apply()
    assert not trial.path.exists()
    assert not (trial.state / "journal.json").exists()


def test_foreign_dropin_is_considered_before_any_mutation(trial):
    other = trial.path.parent / "10-client.conf"
    other.write_text("minlen=24\n")
    with pytest.raises(ValueError):
        trial.apply()
    assert other.read_text() == "minlen=24\n"


@pytest.mark.parametrize("profile", ["sssd", "custom/company", "minimal", ""])
def test_unqualified_authselect_profiles_are_not_reselected(trial, monkeypatch, profile):
    monkeypatch.setattr(password, "command", lambda *args: profile)
    with pytest.raises(ValueError, match="profile"):
        trial.apply()
    assert not trial.path.exists()


def test_module_arguments_cannot_override_policy_unnoticed(trial):
    target = trial.root / "etc/authselect/system-auth"
    target.write_text("password requisite pam_pwquality.so minlen=6\n")
    with pytest.raises(ValueError, match="options"):
        trial.apply()


def test_password_service_cannot_bypass_the_managed_substack(trial):
    (trial.root / "etc/pam.d/passwd").write_text("password sufficient pam_permit.so\n")
    with pytest.raises(ValueError, match="substack"):
        trial.apply()


def test_generated_symlink_must_resolve_to_expected_native_file(trial, tmp_path):
    link = trial.root / "etc/pam.d/system-auth"
    link.unlink()
    foreign = tmp_path / "foreign"
    foreign.write_text("password requisite pam_pwquality.so\n")
    link.symlink_to(foreign)
    with pytest.raises(ValueError, match="target"):
        trial.apply()


def test_external_pam_edit_blocks_rollback_without_overwriting(trial):
    trial.apply()
    foreign = trial.root / "etc/pam.d/passwd"
    changed = foreign.read_text() + "# administrator change\n"
    foreign.write_text(changed)
    with pytest.raises(ValueError, match="drift"):
        trial.rollback()
    assert foreign.read_text() == changed
    assert trial.path.exists()


@pytest.mark.parametrize("change", ["content", "mode", "symlink"])
def test_managed_file_drift_is_preserved_for_manual_review(trial, tmp_path, change):
    trial.apply()
    if change == "content":
        trial.path.write_text("administrator policy\n")
    elif change == "mode":
        trial.path.chmod(0o600)
    else:
        trial.path.unlink()
        destination = tmp_path / "foreign"
        destination.write_text("do not delete")
        trial.path.symlink_to(destination)
    with pytest.raises(ValueError):
        trial.rollback()
    assert trial.path.exists()


def test_prepared_journal_can_recover_a_crash_after_creation(trial, monkeypatch):
    create = trial.create

    def crash():
        create()
        raise OSError("process interrupted before applied journal")

    monkeypatch.setattr(trial, "create", crash)
    with pytest.raises(OSError):
        trial.apply()
    assert trial.load()["phase"] == "prepared"
    with pytest.raises(ValueError, match="Interrupted"):
        trial.verify()
    assert trial.rollback()["status"] == "restored_verified"


def test_atomic_creation_cannot_overwrite_a_file_that_appeared_after_plan(trial, monkeypatch):
    create = trial.create

    def race():
        trial.path.write_text("foreign file\n")
        create()

    monkeypatch.setattr(trial, "create", race)
    with pytest.raises(FileExistsError):
        trial.apply()
    assert trial.path.read_text() == "foreign file\n"
    with pytest.raises(ValueError):
        trial.rollback()
    assert not list(trial.path.parent.glob(".sg-password-*"))


def test_corrupt_journal_cannot_redirect_the_recovery_target(trial):
    trial.apply()
    data = trial.load()
    data["target"] = "etc/shadow"
    (trial.state / "journal.json").write_text(json.dumps(data))
    with pytest.raises(ValueError, match="Invalid"):
        trial.rollback()
    assert trial.path.exists()


def test_extra_metadata_is_not_silently_removed(trial):
    trial.apply()
    try:
        os.setxattr(trial.path, "user.operator", b"preserve")
    except OSError:
        pytest.skip("No extended attributes on this filesystem")
    with pytest.raises(ValueError):
        trial.rollback()
    assert os.getxattr(trial.path, "user.operator") == b"preserve"


@pytest.mark.parametrize("distribution,version,uid,lab", [
    ("ubuntu", "24.04", 0, True), ("rocky", "9", 0, True),
    ("rocky", "10.3", 1000, True), ("rocky", "10.3", 0, False),
])
def test_lab_guard_does_not_expand_production_scope(monkeypatch, distribution, version, uid, lab):
    monkeypatch.setattr(password.platform, "freedesktop_os_release",
                        lambda: dict(ID=distribution, VERSION_ID=version))
    monkeypatch.setattr(password.os, "geteuid", lambda: uid)
    with pytest.raises(ValueError, match="disposable"):
        password.require_lab(lab)
