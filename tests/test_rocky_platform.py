"""Rocky declarations must not enable unrelated enterprise Linux adapters."""

import json
from pathlib import Path

import pytest

from control_catalog import Catalog, load
from lab.platforms import require_trial_platform
from tools import platform_check


@pytest.mark.parametrize("control", Catalog().controls, ids=lambda c: c.id)
def test_exact_rocky_release_without_family_aliases(control):
    assert control.applicable({"ID": "rocky", "VERSION_ID": "10.3"})
    for name, version in [("rocky", "9"), ("rocky", "10.4"),
                          ("rhel", "10.3"), ("almalinux", "10.3")]:
        assert not control.applicable({"ID": name, "VERSION_ID": version})


@pytest.mark.parametrize("control", Catalog().controls, ids=lambda c: c.id)
def test_previous_declaration_remains_loadable_for_recovery(control):
    old = control.declaration
    old["version"] = "1.1.0"
    old["supported_distributions"].remove("rocky")
    del old["supported_versions"]["rocky"]
    recovered = load(old)
    assert recovered.hash != control.hash
    assert recovered.applicable({"ID": "debian", "VERSION_ID": "13"})
    assert recovered.applicable({"ID": "ubuntu", "VERSION_ID": "24.04"})
    assert not recovered.applicable({"ID": "rocky", "VERSION_ID": "10.3"})
    assert recovered.parameter == control.parameter
    assert recovered.desired == control.desired


def test_rocky_cannot_enter_debian_ubuntu_experiments():
    with pytest.raises(SystemExit):
        require_trial_platform({"ID": "rocky", "VERSION_ID": "10.3"}, uid=0)


def test_unknown_distribution_cannot_expand_contract():
    body = Catalog().controls[0].declaration
    body["supported_distributions"].append("rhel")
    body["supported_versions"]["rhel"] = ["10.3"]
    with pytest.raises(ValueError):
        load(body)


def test_model_requires_native_security_and_names_blocked_features():
    root = Path(__file__).resolve().parents[1]
    model = json.loads((root / "platforms/rocky-10.json").read_text())
    assert model["id"] == "rocky"
    assert model["target_versions"] == ["10.3"]
    assert "Enforcing" in model["security_requirements"]["selinux"]
    assert "DEFAULT" in model["security_requirements"]["crypto_policy"]
    assert "Ubuntu/Debian PAM templates" in model["not_enabled"]


@pytest.mark.parametrize("selinux,crypto,expected", [
    ("Enforcing", "DEFAULT", True), ("Permissive", "DEFAULT", False),
    ("Disabled", "DEFAULT", False), ("Enforcing", "FIPS", False),
])
def test_native_diagnostic_requires_qualified_security(monkeypatch, selinux, crypto, expected):
    from types import SimpleNamespace

    commands = []

    def run(command, **kwargs):
        commands.append(command)
        return SimpleNamespace(returncode=0, stdout=selinux if command == ["getenforce"] else crypto)

    monkeypatch.setattr(platform_check.platform, "freedesktop_os_release",
                        lambda: {"ID": "rocky", "VERSION_ID": "10.3"})
    monkeypatch.setattr(platform_check.subprocess, "run", run)
    result = platform_check.inspect()
    assert result["declared_platform"]
    assert result["native_security"]["requirements_met"] is expected
    assert not result["native_security"]["changed"]
    assert commands == [["getenforce"], ["update-crypto-policies", "--show"]]


def test_missing_native_commands_are_not_success(monkeypatch):
    def missing(*args, **kwargs):
        raise FileNotFoundError("native package missing")

    monkeypatch.setattr(platform_check.subprocess, "run", missing)
    result = platform_check.rocky_security()
    assert not result["requirements_met"]
    assert result["selinux"] == result["crypto_policy"] == "unknown"
