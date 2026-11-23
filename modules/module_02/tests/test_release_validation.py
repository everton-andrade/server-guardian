"""Release-gate acceptance tests; subprocess execution fully simulated."""

from __future__ import annotations

import subprocess

import pytest

from modules.module_02 import release_validation as gate

FULL = ("SG02_FINAL_VALIDATION=PASS passed=3/3 mode=full "
        "signed=no authorization_verified=no\n")
DUAL = ("SG02_DUAL=PASS standard=PARTIAL privileged=PASS "
        "standard_unchanged=1531 privileged_unchanged=1563 "
        "standard_indeterminate=25 privileged_indeterminate=0 signed=no\n")
REPORT = ("SG02_FINAL_REPORT=PASS coverage=PASS undeclared=0 "
          "authorized=no signed=no\n")


def fake_runner(outputs, exit_codes=None):
    queue = iter(outputs)
    codes = iter(exit_codes or [0] * len(outputs))

    def runner(*args, **kwargs):
        assert kwargs["check"] is False
        assert kwargs["timeout"] > 0
        assert kwargs["capture_output"] is True
        return subprocess.CompletedProcess(args=args[0], returncode=next(codes),
                                           stdout=next(queue), stderr="")
    return runner


def test_success_requires_three_checks():
    assert gate.evaluate(gate.checks(), fake_runner([FULL, DUAL, REPORT])) == (3, 3)


def test_standard_partial_allowed_when_privileged_complete():
    ok, reason = gate.run_check(gate.checks()[1], fake_runner([DUAL]))
    assert (ok, reason) == (True, "ok")


@pytest.mark.parametrize("bad", [
    "SG02_FINAL_REPORT=PASS coverage=PARTIAL undeclared=0 authorized=no signed=no\n",
    "SG02_FINAL_REPORT=PASS coverage=PASS undeclared=1 authorized=no signed=no\n",
    "SG02_FINAL_REPORT=PASS coverage=PASS undeclared=0 authorized=yes signed=yes\n",
    REPORT + REPORT,
    "not an actual report\n",
])
def test_incorrect_report_cannot_pass(bad):
    ok, _ = gate.run_check(gate.checks()[2], fake_runner([bad]))
    assert not ok


def test_failed_exit_code_overrides_pass_text():
    ok, reason = gate.run_check(gate.checks()[2], fake_runner([REPORT], [1]))
    assert not ok and reason == "exit_1"


def test_privileged_partial_rejected():
    modified = DUAL.replace("SG02_DUAL=PASS", "SG02_DUAL=PARTIAL").replace(
        "privileged=PASS", "privileged=PARTIAL"
    )
    ok, reason = gate.run_check(gate.checks()[1], fake_runner([modified]))
    assert not ok and reason == "coverage_incomplete"


def test_remote_command_is_fixed():
    argv = gate.checks()[2].argv
    assert argv[:3] == ("vagrant", "ssh", "-c")
    assert "sudo -n python3" in argv[3]
    assert "--output /home/vagrant/sg02-evidence/client-final.md" in argv[3]


def test_missing_vm_binary_is_reported():
    def missing(*args, **kwargs):
        raise FileNotFoundError("vagrant")
    ok, reason = gate.run_check(gate.checks()[2], missing)
    assert (ok, reason) == (False, "FileNotFoundError")


def test_missing_report_still_runs_all_checks():
    assert gate.evaluate(gate.checks(), fake_runner([FULL, DUAL, "missing"])) == (2, 3)
