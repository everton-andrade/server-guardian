"""SG03 contract gates; crypto interfaces are substituted only in unit tests."""
from __future__ import annotations

from copy import deepcopy
import hashlib
import json
import unittest
from typing import Any

from modules.module_03.privileged_read.verified import (
    DOMAIN, VerificationError, verify_response,
)


def dump(doc: dict[str, Any]) -> bytes:
    return json.dumps(doc, sort_keys=True, separators=(",", ":")).encode()


class AuthenticatedTests(unittest.TestCase):
    def setUp(self) -> None:
        self.request: dict[str, Any] = {
            "schema": 1, "purpose": "sg00.sysctl-read-authorization.v1",
            "operation": "SG03_SYSCTL_READ_V1",
            "parameter": "fs.protected_symlinks",
            "request_id": "request-1", "execution_id": "execution-1",
            "controller_id": "controller-1", "server_id": "server-1",
            "issued_at": "2026-11-17T12:00:00Z",
            "expires_at": "2026-11-17T12:01:00Z",
            "nonce": "a" * 48, "signature": "controller-sig",
        }
        value = {
            "schema": "sg00.sysctl-read-value.v1",
            "parameter": "fs.protected_symlinks", "value": 1,
            "changed": False, "source": "procfs",
        }
        receipt = {
            "schema": "sg00.lynis-broker-receipt.v1",
            "request_id": "request-1", "execution_id": "execution-1",
            "controller_id": "controller-1", "server_id": "server-1",
            "operation": "SG03_SYSCTL_READ_V1",
            "result_sha256": hashlib.sha256(dump(value)).hexdigest(),
            "signature": "broker-sig",
        }
        broker = {
            "schema": "sg00.sysctl-broker-result.v1",
            "request_id": "request-1", "execution_id": "execution-1",
            "controller_id": "controller-1", "server_id": "server-1",
            "operation": "SG03_SYSCTL_READ_V1",
            "parameter": "fs.protected_symlinks",
            "completed_at": "2026-11-17T12:00:10Z",
            "result": value, "broker_receipt": receipt,
        }
        self.outer: dict[str, Any] = {
            "schema": "sg00.sysctl-agent-result.v1",
            "request_id": "request-1", "execution_id": "execution-1",
            "server_id": "agent-1", "broker_server_id": "server-1",
            "operation": "SG03_SYSCTL_READ_V1",
            "parameter": "fs.protected_symlinks",
            "broker_result": broker, "signature": "agent-sig",
        }

    @staticmethod
    def signature(data: bytes, signature: str, pin: Any) -> bool:
        if signature == "controller-sig":
            return data.startswith(DOMAIN) and pin["id"] == "controller-1"
        return signature == "agent-sig" and pin["id"] == "agent-1"

    @staticmethod
    def broker(receipt: Any, request: Any, value: Any, pin: Any) -> bool:
        return (receipt["signature"] == "broker-sig"
                and pin["id"] == "broker-1"
                and receipt["result_sha256"] == hashlib.sha256(
                    dump(value)).hexdigest())

    def validate(self) -> object:
        return verify_response(
            dump(self.request), dump(self.outer),
            agent_pin={"id": "agent-1"}, broker_pin={"id": "broker-1"},
            controller_pin={"id": "controller-1"},
            agent_verify=self.signature, broker_verify=self.broker,
        )

    def test_verified(self) -> None:
        reading = self.validate()
        self.assertEqual(reading.observation(), {"status": "collected", "value": "1"})

    def test_no_extra_outer_field(self) -> None:
        self.outer["trusted"] = True
        with self.assertRaises(VerificationError):
            self.validate()

    def test_parameter_binding(self) -> None:
        self.outer["parameter"] = "fs.protected_hardlinks"
        with self.assertRaises(VerificationError):
            self.validate()

    def test_no_boolean_as_int(self) -> None:
        self.outer["broker_result"]["result"]["value"] = True
        with self.assertRaises(VerificationError):
            self.validate()

    def test_broker_value_not_modified(self) -> None:
        self.outer["broker_result"]["result"]["changed"] = True
        with self.assertRaises(VerificationError):
            self.validate()

    def test_no_broker_receipt(self) -> None:
        del self.outer["broker_result"]["broker_receipt"]
        with self.assertRaises(VerificationError):
            self.validate()

    def test_fake_broker_hash(self) -> None:
        self.outer["broker_result"]["broker_receipt"]["result_sha256"] = "0" * 64
        with self.assertRaises(VerificationError):
            self.validate()

    def test_request_unapproved_parameter(self) -> None:
        self.request["parameter"] = "kernel.hostname"
        with self.assertRaises(VerificationError):
            self.validate()

    def test_invalid_agent_signature(self) -> None:
        self.outer["signature"] = "bogus"
        with self.assertRaises(VerificationError):
            self.validate()

    def test_missing_controller_signature(self) -> None:
        self.request["signature"] = "bogus"
        with self.assertRaises(VerificationError):
            self.validate()

    def test_duplicate_json_fields(self) -> None:
        response = dump(self.outer)
        response = response.replace(b'"schema":', b'"schema":"duplicate","schema":', 1)
        with self.assertRaises(VerificationError):
            verify_response(
                dump(self.request), response,
                agent_pin={"id": "agent-1"},
                broker_pin={"id": "broker-1"},
                controller_pin={"id": "controller-1"},
                agent_verify=self.signature, broker_verify=self.broker,
            )

    def test_wrong_machine(self) -> None:
        self.outer["broker_server_id"] = "server-elsewhere"
        with self.assertRaises(VerificationError):
            self.validate()

    def test_value_swap(self) -> None:
        self.outer["broker_result"]["result"]["value"] = 0
        with self.assertRaises(VerificationError):
            self.validate()

    def test_wrong_receipt_operation(self) -> None:
        self.outer["broker_result"]["broker_receipt"]["operation"] = "other"
        with self.assertRaises(VerificationError):
            self.validate()

    def test_request_does_not_mutate(self) -> None:
        original = deepcopy(self.outer)
        self.validate()
        self.assertEqual(self.outer, original)


if __name__ == "__main__":
    unittest.main()
