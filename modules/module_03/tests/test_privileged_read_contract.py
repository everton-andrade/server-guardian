"""Unit tests for SG03-only privileged read proposal."""
from __future__ import annotations

import unittest

from modules.module_03.privileged_read.contract import (
    ReadContractError,
    ReadProposal,
    make_proposal,
    validate_observations,
)


class ReadContractTests(unittest.TestCase):
    def setUp(self) -> None:
        self.proposal = make_proposal()
        self.result = {"observations": {
            key: {"status": "collected", "value": "1"}
            for key in self.proposal.keys
        }}

    def test_metadata_never_authorizes(self) -> None:
        self.assertFalse(self.proposal.as_dict()["execution_authorized"])

    def test_closed_keys(self) -> None:
        with self.assertRaises(ReadContractError):
            make_proposal(("kernel.kptr_restrict",))

    def test_duplicate_keys(self) -> None:
        with self.assertRaises(ReadContractError):
            make_proposal(("fs.protected_symlinks", "fs.protected_symlinks"))

    def test_reject_true_authorization(self) -> None:
        with self.assertRaises(ReadContractError):
            ReadProposal(1, self.proposal.operation, "03", self.proposal.keys, True)

    def test_reject_bool_schema(self) -> None:
        with self.assertRaises(ReadContractError):
            ReadProposal(True, self.proposal.operation, "03", self.proposal.keys)

    def test_valid_observations(self) -> None:
        self.assertEqual(len(validate_observations(self.result, self.proposal)), 2)

    def test_reject_extra_key(self) -> None:
        self.result["observations"]["kernel.kptr_restrict"] = {
            "status": "collected", "value": "1"
        }
        with self.assertRaises(ReadContractError):
            validate_observations(self.result, self.proposal)

    def test_reject_unexpected_value(self) -> None:
        key = self.proposal.keys[0]
        self.result["observations"][key]["value"] = "2"
        with self.assertRaises(ReadContractError):
            validate_observations(self.result, self.proposal)

    def test_reject_status_with_value(self) -> None:
        key = self.proposal.keys[0]
        self.result["observations"][key]["status"] = "permission_denied"
        with self.assertRaises(ReadContractError):
            validate_observations(self.result, self.proposal)

    def test_reject_missing_key(self) -> None:
        del self.result["observations"][self.proposal.keys[0]]
        with self.assertRaises(ReadContractError):
            validate_observations(self.result, self.proposal)

    def test_reject_spurious_metadata(self) -> None:
        self.result["authorized"] = True
        with self.assertRaises(ReadContractError):
            validate_observations(self.result, self.proposal)


if __name__ == "__main__":
    unittest.main()
