"""Cross-platform boundaries must not turn a missing target into an approval."""

import hashlib
import json
from pathlib import Path
import runpy

import pytest

from lab.platforms import postgresql_permissions, require_trial_platform
from lab.isolated_controls import verify_cache
from lab.isolation_report import case_paths
from lab import ubuntu_report_trial as report
from tools.usg_integration.adapter import Adapter
from tools import platform_check
from lab.remote_trial import RemoteTrial


@pytest.mark.parametrize("identity", [("debian", "13"), ("ubuntu", "24.04")])
def test_explicit_lab_platform(identity):
    release = dict(zip(("ID", "VERSION_ID"), identity))
    assert require_trial_platform(release, uid=0) == identity
    with pytest.raises(SystemExit):
        require_trial_platform(release, uid=1000)


@pytest.mark.parametrize("identity", [("debian", "12"), ("ubuntu", "13"), ("other", "24.04")])
def test_no_release_number_only_allowlist(identity):
    with pytest.raises(SystemExit):
        require_trial_platform(dict(zip(("ID", "VERSION_ID"), identity)), uid=0)


def cluster(root, version, name):
    path = root / version / name
    path.mkdir(parents=True)
    for file in ("start.conf", "pg_ctl.conf", "postgresql.conf"):
        (path / file).write_text("keep existing database configuration\n")
        (path / file).chmod(0o644)
    return path


def test_native_postgresql_versions_and_multiple_clusters(tmp_path):
    cluster(tmp_path, "16", "legacy")
    cluster(tmp_path, "17", "client")
    targets = postgresql_permissions(tmp_path)
    assert len(targets) == 6
    assert {Path(p).parent.name for p in targets} == {"legacy", "client"}
    assert set(targets.values()) == {0o640}


def test_missing_cluster_is_not_success(tmp_path):
    with pytest.raises(ValueError, match="No installed"):
        postgresql_permissions(tmp_path)
    with pytest.raises(ValueError, match="No applicable"):
        report.PermissionTrial(tmp_path / "state").execute("empty", {})


def test_native_database_permissions_are_never_relaxed(tmp_path):
    path = cluster(tmp_path, "17", "private") / "postgresql.conf"
    path.chmod(0o600)
    assert postgresql_permissions(tmp_path)[str(path)] == 0o600


def test_database_symlinks_and_partial_clusters_refused(tmp_path):
    path = cluster(tmp_path, "17", "main")
    (path / "start.conf").unlink()
    with pytest.raises(ValueError, match="Incomplete"):
        postgresql_permissions(tmp_path)
    (path / "start.conf").symlink_to(path / "pg_ctl.conf")
    with pytest.raises(ValueError, match="linked"):
        postgresql_permissions(tmp_path)


def test_database_permission_change_restores_existing_version(tmp_path, monkeypatch):
    monkeypatch.setattr(report.files.os, "fchown", lambda *args: None)
    root = tmp_path / "db"
    cluster(root, "17", "tenant")
    monkeypatch.setattr(report, "STATE", tmp_path / "journal")
    monkeypatch.setattr(report, "postgresql_permissions", lambda: postgresql_permissions(root))
    for path in root.rglob("*.conf"):
        path.chmod(0o644)
    report.run("DBS-1828", False)
    assert all(p.stat().st_mode & 0o777 == 0o640 for p in root.rglob("*.conf"))
    report.run("DBS-1828", True)
    assert all(p.stat().st_mode & 0o777 == 0o644 for p in root.rglob("*.conf"))


@pytest.mark.parametrize("algorithm", ["sha256", "sha512"])
def test_published_image_digest_algorithms(tmp_path, algorithm):
    image = tmp_path / "image"
    image.write_bytes(b"official image fixture")
    provenance = dict(algorithm=algorithm, digest=hashlib.new(algorithm, image.read_bytes()).hexdigest())
    verify_cache(image, provenance)
    image.write_bytes(b"tampered")
    with pytest.raises(ValueError, match="checksum"):
        verify_cache(image, provenance)


def test_report_uses_selected_guest_not_ubuntu_default(tmp_path):
    (tmp_path / "summary.json").write_text(json.dumps({"distribution": {"name": "debian"}}))
    assert case_paths(tmp_path, {"scenario": "fresh_supported_set_combination"}) == [(tmp_path / "cases/combined", "debian")]


def test_usg_never_requests_ubuntu_subscription_on_debian(monkeypatch):
    monkeypatch.setattr("tools.usg_integration.adapter.platform.freedesktop_os_release", lambda: {"ID": "debian", "VERSION_ID": "13"})
    result = Adapter().prepare()
    assert result["status"] == "not_applicable"
    assert not result["execution_enabled"]


def test_old_python_has_actionable_installer_error(monkeypatch):
    monkeypatch.setattr("sys.version_info", (3, 8, 10))
    with pytest.raises(SystemExit, match="Python 3.10"):
        runpy.run_path(str(Path(__file__).parents[1] / "guardian-install.py"))


def test_dns_absence_is_blocked_not_downgraded(monkeypatch):
    monkeypatch.setattr(platform_check.platform, "freedesktop_os_release", lambda: {"ID": "debian", "VERSION_ID": "13"})
    monkeypatch.setattr(platform_check.shutil, "which", lambda name: None)
    result = platform_check.inspect(verify_dns=True)
    assert result["declared_platform"]
    assert result["dns"]["status"] == "blocked"
    assert not result["dns"]["changed"]
    assert result["usg"] == "not_applicable"


def test_strict_dns_failure_has_no_plaintext_fallback(monkeypatch):
    from types import SimpleNamespace
    monkeypatch.setattr(platform_check.platform, "freedesktop_os_release", lambda: {"ID": "debian", "VERSION_ID": "13"})
    monkeypatch.setattr(platform_check.shutil, "which", lambda name: "/usr/bin/resolvectl")
    monkeypatch.setattr(platform_check.subprocess, "run", lambda *a, **k: SimpleNamespace(returncode=1))
    result = platform_check.inspect(verify_dns=True)
    assert result["dns"]["status"] == "failed"
    assert not result["dns"]["changed"]


@pytest.mark.parametrize("module,action", [("../payload", "apply"), ("scap_access_block_trial; reboot", "apply"), ("scap_access_block_trial", "shell"), ("scap_block_trial", "verify-restored")])
def test_async_trial_cannot_become_an_arbitrary_root_command(module, action):
    with pytest.raises(ValueError, match="Unknown"):
        RemoteTrial(None, None).run(module, action)
