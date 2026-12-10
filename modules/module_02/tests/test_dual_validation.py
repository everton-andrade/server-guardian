"""Negative and positive tests for independently executed privilege checks."""

import subprocess

import pytest

from modules.module_02.dual_validation import (
    parse_result,
    run_check,
    summarize,
)


KEYS = (
    "unchanged", "modified", "created", "removed", "indeterminate",
    "inaccessible_before", "inaccessible_after", "walk_errors_before",
    "walk_errors_after",
)


def _line(mode, status="PASS", **overrides):
    values = dict.fromkeys(KEYS, 0)
    values["unchanged"] = 1563
    values.update(overrides)
    return (f"SG02_ACCESS={status} mode={mode} "
            + " ".join(f"{key}={value}" for key, value in values.items()))


def test_realistic_comparison():
    standard = parse_result(_line("standard", "PARTIAL", unchanged=1531,
                                  indeterminate=25, inaccessible_before=25,
                                  inaccessible_after=25, walk_errors_before=3,
                                  walk_errors_after=3), "standard")
    privileged = parse_result(_line("privileged"), "privileged")
    summary = summarize(standard, privileged)
    assert "SG02_DUAL=PASS" in summary
    assert "standard_indeterminate=25" in summary
    assert "signed=no" in summary


@pytest.mark.parametrize("text", [
    "", "SG02_ACCESS=FAIL mode=standard", "SG02_ACCESS=PASS mode=standard",
    _line("standard") + "\n" + _line("standard"),
    _line("privileged"),
    _line("standard").replace("unchanged=1563", "unchanged=-1"),
    _line("standard").replace("unchanged=1563", "unchanged=oops"),
    _line("standard").replace("modified=0", "modified=1"),
    _line("standard").replace("unchanged=1563", "unchanged=10000001"),
    _line("standard") + " extra=2",
])
def test_malformed_output_is_rejected(text):
    with pytest.raises(ValueError):
        parse_result(text, "standard")


def test_reject_incorrect_order():
    one = parse_result(_line("standard"), "standard")
    two = parse_result(_line("privileged"), "privileged")
    with pytest.raises(ValueError):
        summarize(two, one)


def test_fixed_vagrant_command_and_privilege():
    calls = []

    def runner(argv, **kwargs):
        calls.append((argv, kwargs))
        mode = "privileged" if "sudo -n" in argv[3] else "standard"
        return subprocess.CompletedProcess(argv, 0, _line(mode), "")

    run_check("standard", runner)
    run_check("privileged", runner)
    assert "sudo" not in calls[0][0][3]
    assert "sudo -n" in calls[1][0][3]
    assert all(call[1]["timeout"] == 240 for call in calls)


def test_partial_exit_code_three_is_supported():
    def runner(argv, **kwargs):
        return subprocess.CompletedProcess(
            argv, 3, _line("standard", "PARTIAL", indeterminate=1), ""
        )
    assert run_check("standard", runner).status == "PARTIAL"


def test_reject_wrong_exit_code():
    def runner(argv, **kwargs):
        return subprocess.CompletedProcess(argv, 0, _line("standard", "PARTIAL", indeterminate=1), "")
    with pytest.raises(ValueError):
        run_check("standard", runner)


def test_reject_excess_output():
    def runner(argv, **kwargs):
        return subprocess.CompletedProcess(argv, 0, "x" * 16385, "")
    with pytest.raises(ValueError):
        run_check("standard", runner)
