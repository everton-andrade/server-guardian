"""Security preflight must normalize output without accepting weaker policies."""

import hashlib
import json
from types import SimpleNamespace

import pytest

from lab import rocky_qualification as rocky
from lab.manage import Lab
from lab import manage


def test_native_security_output_newlines_are_accepted_and_rpms_stay_verified(tmp_path, monkeypatch):
    calls = []

    def command(lab, vm, script, **kwargs):
        calls.append(script)
        if script == "getenforce":
            return "Enforcing\n"
        if script == "update-crypto-policies --show":
            return "DEFAULT\n"
        return "Verified native RPM installation\n"

    monkeypatch.setattr(rocky, "command", command)
    matrix = object.__new__(rocky.RockyMatrix)
    matrix.bootstrap(SimpleNamespace(root=tmp_path), {})
    assert "gpgcheck=1" in calls[-1] and "gpgcheck=0" not in calls[-1]
    assert "/RPM-GPG-KEY-Rocky-10" in calls[-1]
    assert (tmp_path / "rpm-install.log").is_file()


@pytest.mark.parametrize("selinux,crypto", [("Permissive", "DEFAULT"), ("Disabled", "DEFAULT"),
                                           ("Enforcing", "FIPS")])
def test_unqualified_native_policy_refused_before_package_changes(tmp_path, monkeypatch, selinux, crypto):
    def command(lab, vm, script, **kwargs):
        assert script in {"getenforce", "update-crypto-policies --show"}
        return (selinux if script == "getenforce" else crypto) + "\n"

    monkeypatch.setattr(rocky, "command", command)
    with pytest.raises(AssertionError):
        object.__new__(rocky.RockyMatrix).bootstrap(SimpleNamespace(root=tmp_path), {})
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("memory", [True, "1536", 0, 16384, 1.5])
def test_invalid_vm_resource_request_cannot_launch_qemu(memory):
    with pytest.raises(ValueError, match="memory_mb"):
        object.__new__(Lab).up(dict(memory_mb=memory))


def test_ssh_disconnect_during_poweroff_requires_actual_process_exit(monkeypatch):
    remaining = iter([123, None, None])
    lab = SimpleNamespace(process=lambda vm: next(remaining, None),
                          ssh=lambda *a, **k: SimpleNamespace(returncode=255, stderr="Connection closed"))
    monkeypatch.setattr(manage.time, "sleep", lambda seconds: None)
    Lab.down(lab, dict(name="owned-test-vm"))


def test_ssh_failure_is_not_a_success_when_the_vm_stays_running(monkeypatch):
    times = iter([0, 91])
    lab = SimpleNamespace(process=lambda vm: 123,
                          ssh=lambda *a, **k: SimpleNamespace(returncode=255, stderr="Denied"))
    monkeypatch.setattr(manage.time, "monotonic", lambda: next(times))
    with pytest.raises(RuntimeError, match="still running"):
        Lab.down(lab, dict(name="owned-test-vm"))


def test_resume_refuses_changed_offline_dependencies_before_starting_vm(tmp_path):
    manifest = tmp_path / "qemu.json"
    manifest.write_text("{}")
    artifact = tmp_path / "candidate.zip"
    artifact.write_bytes(b"unchanged candidate")
    output = tmp_path / "matrix"
    (output / "controller").mkdir(parents=True)
    wheels = tmp_path / "wheels"
    wheels.mkdir()
    (wheels / "dependency.whl").write_bytes(b"different wheel")
    (output / "summary.json").write_text(json.dumps(dict(
        artifact_sha256=hashlib.sha256(artifact.read_bytes()).hexdigest(),
        scenarios=[], wheel_sha256={"dependency.whl": "0" * 64})))
    with pytest.raises(ValueError, match="same offline wheelhouse"):
        rocky.RockyMatrix(SimpleNamespace(base_manifest=manifest, artifact=artifact,
                                          output=output, wheelhouse=wheels, resume=True))
