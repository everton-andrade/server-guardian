"""Regression tests for bounded and privacy-conscious inventory."""
from __future__ import annotations

import hashlib
import json
from email.message import Message

from modules.module_08.distribution.environment_inventory import (
    inventory_environment,
)


class FakeDistribution:
    def __init__(self, name: str, version: str, license_id: str | None) -> None:
        info = Message()
        info["Name"] = name
        if license_id is not None:
            info["License-Expression"] = license_id
        self.metadata = info
        self.version = version


def test_sorted_deterministic_inventory() -> None:
    packages = [FakeDistribution("Zeta", "1.0", "MIT"),
                FakeDistribution("alpha_pkg", "2.0", "Apache-2.0")]
    first = inventory_environment(packages)
    second = inventory_environment(list(reversed(packages)))
    assert first == second
    assert [item["name"] for item in first["packages"]] == ["alpha-pkg", "zeta"]
    canonical = json.dumps(first["packages"], sort_keys=True, separators=(",", ":"),
                           ensure_ascii=True).encode("ascii")
    assert first["inventory_sha256"] == hashlib.sha256(canonical).hexdigest()
    assert first["complete_metadata"] is True
    assert first["security_audit_complete"] is False


def test_missing_license_does_not_pass() -> None:
    output = inventory_environment([FakeDistribution("foo", "1", None)])
    assert output["complete_metadata"] is False
    assert "license metadata requires review: foo" in output["issues"]


def test_invalid_and_duplicate_names_are_rejected() -> None:
    output = inventory_environment([
        FakeDistribution("Foo_Bar", "1", "MIT"),
        FakeDistribution("foo-bar", "2", "MIT"),
        FakeDistribution("bad/name", "1", "MIT"),
    ])
    assert output["count"] == 1
    assert len(output["issues"]) == 2


def test_invalid_version_is_reported() -> None:
    output = inventory_environment([FakeDistribution("foo", "\n", "MIT")])
    assert output["complete_metadata"] is False
    assert "invalid version: foo" in output["issues"]


def test_limit_is_fail_closed() -> None:
    packages = (FakeDistribution(f"item{i}", "1", "MIT") for i in range(2050))
    output = inventory_environment(packages)
    assert output["count"] == 2048
    assert "package limit exceeded" in output["issues"]


def test_no_path_or_email_in_output() -> None:
    output = inventory_environment([FakeDistribution("pkg", "1", "MIT")])
    assert "location" not in str(output).lower()
    assert "email" not in str(output).lower()
    assert "security_audit_complete" in output
