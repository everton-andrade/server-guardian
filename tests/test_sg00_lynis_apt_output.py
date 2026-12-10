"""Ensure the broker returns bounded original failure output, not just code 100."""
from __future__ import annotations

from sg00_lynis_apt_install import CommandResult, _diagnostic_tail, install_lynis


def _plan(_runner: object) -> dict[str, object]:
    return {
        "source_metadata_verified": True,
        "packages": ["lynis"],
        "versions": {"lynis": "3.0.7-1"},
    }


def _missing() -> dict[str, object]:
    return {"installed": False, "functional": False}


def test_apt_error_preserved_in_bounded_receipt() -> None:
    output = "Err:1 https://example.invalid/ubuntu lynis\nE: Failed to fetch\n"
    receipt = install_lynis(
        runner=lambda _argv, _timeout: CommandResult(100, output),
        inspector=_missing, plan=_plan,
    )
    assert receipt["status"] == "failed"
    assert receipt["returncode"] == 100
    assert receipt["apt_output_tail"] == output
    assert receipt["changed"] == "unknown"


def test_diagnostic_tail_is_printable_and_bounded() -> None:
    output = "A" * 5000 + "\x00\x1b\nE: DNS failed"
    tail = _diagnostic_tail(output)
    assert len(tail) <= 2048
    assert "\x00" not in tail and "\x1b" not in tail
    assert tail.endswith("E: DNS failed")


def test_timeout_does_not_become_success() -> None:
    receipt = install_lynis(
        runner=lambda _argv, _timeout: CommandResult(None, "", True, "timeout"),
        inspector=_missing, plan=_plan,
    )
    assert receipt["status"] == "failed"
    assert receipt["timed_out"] is True
    assert receipt["apt_output_tail"] == ""
