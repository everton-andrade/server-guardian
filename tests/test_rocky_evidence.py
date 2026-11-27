"""Success labels never replace actual scenario coverage or application checks."""

import json

import pytest

from lab.verify_rocky_qualification import check_api, check_password, check_summary, REQUIRED
from control_catalog import Catalog


def complete():
    rows = [dict(scenario=s, status="passed") for s in REQUIRED]
    rows += [dict(scenario="clean_prepared_checkpoint_independent", control=c.id, status="passed")
             for c in Catalog().controls]
    return dict(distribution=dict(name="rocky"), scenarios=rows)


def test_complete_bounded_scope_is_accepted():
    check_summary(complete())


@pytest.mark.parametrize("damage", ["missing", "duplicate", "failed", "other_os"])
def test_partial_or_misleading_qualification_is_refused(damage):
    data = complete()
    if damage == "missing":
        data["scenarios"].pop()
    elif damage == "duplicate":
        data["scenarios"].append(data["scenarios"][-1])
    elif damage == "failed":
        data["scenarios"][0]["status"] = "failed"
    else:
        data["distribution"]["name"] = "ubuntu"
    with pytest.raises(ValueError):
        check_summary(data)


@pytest.mark.parametrize("checks", [[], [dict(status="passed")] * 6,
                                   [dict(status="passed")] * 6 + [dict(status="failed")]])
def test_http_200_or_success_label_does_not_approve_failed_or_missing_checks(checks):
    with pytest.raises(ValueError):
        check_api(dict(status="passed", checks=checks))


def test_duplicate_checks_cannot_masquerade_as_seven_invariants():
    with pytest.raises(ValueError):
        check_api(dict(status="passed", checks=[dict(name="health", status="passed")] * 7))


def test_seven_distinct_successful_checks_are_accepted():
    check_api(dict(status="passed", checks=[dict(name=str(i), status="passed") for i in range(7)]))


def test_before_boot_password_success_cannot_replace_after_boot_proof(tmp_path):
    (tmp_path / "root-and-user-password-enforced.json").write_text(json.dumps(dict(
        status="passed", below_minimum_rejected_by_native_pam=True,
        rejection_preserved_password=True, adequate_password_accepted=True,
        non_root_below_minimum_rejected=True, non_root_adequate_password_accepted=True,
        existing_credentials_unchanged=True)))
    with pytest.raises(FileNotFoundError):
        check_password(tmp_path)
