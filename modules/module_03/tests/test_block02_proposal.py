"""Negative and positive tests of the non-executable Block 02 proposal."""
from __future__ import annotations

import copy
import unittest

from modules.module_03.block02.contract import propose_kptr


def sample() -> dict:
    return {
        "module_id": "03",
        "phase": "diagnostic_only",
        "execution_authorized": False,
        "changes_performed": False,
        "inventory": {
            "distribution": "ubuntu", "version": "22.04",
            "supported_target": True,
        },
        "controls": [{
            "control_id": "SG-03-KPTR",
            "key": "kernel.kptr_restrict",
            "desired": "2",
            "risk": "low",
            "observed": {"status": "collected", "value": "1"},
            "verdict": "deviation", "applicability": "applicable",
        }],
    }


class Block02ProposalTests(unittest.TestCase):
    def test_proposal_is_never_authorization(self) -> None:
        result = propose_kptr(sample()).as_json_document()
        self.assertFalse(result["execution_authorized"])
        self.assertFalse(result["broker_operation_defined"])
        self.assertFalse(result["mutation_performed"])
        self.assertEqual(result["observed_value"], "1")

    def test_reject_unsupported_host(self) -> None:
        plan = sample()
        plan["inventory"]["distribution"] = "debian"
        with self.assertRaises(ValueError):
            propose_kptr(plan)

    def test_reject_unverified_inventory(self) -> None:
        plan = sample()
        plan["inventory"]["supported_target"] = False
        with self.assertRaises(ValueError):
            propose_kptr(plan)

    def test_reject_unreviewed_applicability(self) -> None:
        plan = sample()
        plan["controls"][0]["verdict"] = "review_required"
        with self.assertRaises(ValueError):
            propose_kptr(plan)

    def test_reject_duplicate_control(self) -> None:
        plan = sample()
        plan["controls"].append(copy.deepcopy(plan["controls"][0]))
        with self.assertRaises(ValueError):
            propose_kptr(plan)

    def test_reject_injected_authorization(self) -> None:
        plan = sample()
        plan["execution_authorized"] = True
        with self.assertRaises(ValueError):
            propose_kptr(plan)

    def test_reject_invalid_kernel_value(self) -> None:
        plan = sample()
        plan["controls"][0]["observed"]["value"] = "999"
        with self.assertRaises(ValueError):
            propose_kptr(plan)


if __name__ == "__main__":
    unittest.main()
