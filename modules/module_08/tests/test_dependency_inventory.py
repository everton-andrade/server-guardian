"""Regression tests for a conservative dependency metadata inventory."""
from __future__ import annotations

from email.message import Message

import pytest
from importlib.metadata import PackageNotFoundError

from modules.module_08.distribution.dependency_inventory import (
    inspect_dependencies,
)


class FakeDistribution:
    """Small distribution-like fixture with no filesystem access."""

    def __init__(self, version: str, expression: str | None = None) -> None:
        self.version = version
        self.metadata = Message()
        if expression is not None:
            self.metadata["License-Expression"] = expression


def test_known_license_is_recorded_not_approved() -> None:
    report = inspect_dependencies(("example",),
                                  lambda _: FakeDistribution("1.2", "MIT"))
    assert report["complete"] is True
    assert report["legal_review_required"] is True
    assert report["entries"][0]["license_expression"] == "MIT"


def test_missing_license_requires_review() -> None:
    report = inspect_dependencies(("example",),
                                  lambda _: FakeDistribution("1.2"))
    assert report["complete"] is False
    assert "license metadata absent: example" in report["issues"]


def test_missing_package_fails_closed() -> None:
    def missing(_: str) -> FakeDistribution:
        raise PackageNotFoundError("example")

    report = inspect_dependencies(("example",), missing)
    assert report["complete"] is False
    assert report["entries"][0]["status"] == "missing"


def test_output_is_deterministic_under_order_changes() -> None:
    lookup = lambda _: FakeDistribution("1.2", "Apache-2.0")
    first = inspect_dependencies(("a", "b"), lookup)
    second = inspect_dependencies(("b", "a"), lookup)
    assert first["inventory_sha256"] == second["inventory_sha256"]
    assert first["entries"] == second["entries"]


@pytest.mark.parametrize("names", [(), ("a", "a"), ("../secret",), ("",)])
def test_reject_invalid_scope(names: tuple[str, ...]) -> None:
    with pytest.raises(ValueError):
        inspect_dependencies(names)


def test_sanitizes_bad_version() -> None:
    report = inspect_dependencies(("x",),
                                  lambda _: FakeDistribution("1\n2", "MIT"))
    assert not report["complete"]
    assert report["entries"][0]["version"] is None
