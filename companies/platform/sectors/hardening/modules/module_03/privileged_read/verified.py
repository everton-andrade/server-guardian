"""Verify SG00 authenticated sysctl observations; never perform privileged I/O."""
from __future__ import annotations

from dataclasses import dataclass
import json
from typing import Any, Callable, Mapping

ALLOWED = frozenset({"fs.protected_hardlinks", "fs.protected_symlinks"})
OPERATION = "SG03_SYSCTL_READ_V1"
PURPOSE = "sg00.sysctl-read-authorization.v1"
DOMAIN = b"server-guardian/sg03/sysctl-read/authorization/v1\0"
REQUEST_FIELDS = frozenset({
    "schema", "purpose", "operation", "parameter", "request_id",
    "execution_id", "controller_id", "server_id", "issued_at",
    "expires_at", "nonce", "signature",
})
OUTER_FIELDS = frozenset({
    "schema", "request_id", "execution_id", "server_id",
    "broker_server_id", "operation", "parameter", "broker_result",
    "signature",
})
BROKER_FIELDS = frozenset({
    "schema", "request_id", "execution_id", "controller_id",
    "server_id", "operation", "parameter", "completed_at",
    "result", "broker_receipt",
})
VALUE_FIELDS = frozenset({"schema", "parameter", "value", "changed", "source"})
RECEIPT_FIELDS = frozenset({
    "schema", "request_id", "execution_id", "controller_id",
    "server_id", "operation", "result_sha256", "signature",
})
AgentVerifier = Callable[[bytes, str, Mapping[str, str]], bool]
BrokerVerifier = Callable[[object, dict[str, Any], dict[str, Any],
                           Mapping[str, str]], bool]


class VerificationError(ValueError):
    """Response cannot be independently authenticated or bound."""


@dataclass(frozen=True)
class VerifiedReading:
    """A reading returned only after independent signature checks."""

    parameter: str
    value: int
    request_id: str
    execution_id: str
    server_id: str

    def observation(self) -> dict[str, str]:
        """Convert to an SG03 observation after authentication."""
        return {"status": "collected", "value": str(self.value)}


def _unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise VerificationError("Duplicate JSON member")
        result[key] = value
    return result


def _reject_constant(_value: str) -> None:
    raise VerificationError("Non-finite JSON number")


def _load(payload: bytes, limit: int) -> dict[str, Any]:
    if type(payload) is not bytes or not 0 < len(payload) <= limit:
        raise VerificationError("Invalid document size")
    try:
        obj = json.loads(payload.decode("utf-8"),
                         object_pairs_hook=_unique,
                         parse_constant=_reject_constant)
    except (UnicodeError, ValueError) as exc:
        raise VerificationError("Invalid document JSON") from exc
    if type(obj) is not dict:
        raise VerificationError("Document must be an object")
    return obj


def _shape(obj: object, fields: frozenset[str]) -> dict[str, Any]:
    if type(obj) is not dict or set(obj) != fields:
        raise VerificationError("Invalid document fields")
    return obj


def _canonical(value: dict[str, Any]) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode("utf-8")


def _match(request: dict[str, Any], candidate: dict[str, Any],
           fields: tuple[str, ...]) -> None:
    if any(candidate.get(field) != request[field] for field in fields):
        raise VerificationError("Request binding mismatch")


def _pins(pin: Mapping[str, str]) -> None:
    if not isinstance(pin, Mapping) or not pin.get("id"):
        raise VerificationError("Missing pinned identity")
    if not isinstance(pin.get("id"), str):
        raise VerificationError("Invalid identity")


def verify_response(
    request_bytes: bytes,
    response_bytes: bytes,
    *,
    agent_pin: Mapping[str, str],
    broker_pin: Mapping[str, str],
    controller_pin: Mapping[str, str],
    agent_verify: AgentVerifier | None = None,
    broker_verify: BrokerVerifier | None = None,
) -> VerifiedReading:
    """Authenticate both Ed25519 domains and all request/response bindings.

    The default verifiers are the SG00 implementations. Injected verifiers
    exist solely for deterministic unit tests, not for production bypasses.
    """
    request = _shape(_load(request_bytes, 4096), REQUEST_FIELDS)
    outer = _shape(_load(response_bytes, 65536), OUTER_FIELDS)
    for pin in (agent_pin, controller_pin):
        _pins(pin)
    if not isinstance(broker_pin, Mapping) or not broker_pin:
        raise VerificationError("Missing pinned broker key")
    if (type(request["schema"]) is not int or request["schema"] != 1
            or request["purpose"] != PURPOSE
            or request["operation"] != OPERATION
            or type(request["parameter"]) is not str
            or request["parameter"] not in ALLOWED
            or request["controller_id"] != controller_pin["id"]):
        raise VerificationError("Invalid signed request scope")
    for key in ("request_id", "execution_id", "controller_id", "server_id",
                "issued_at", "expires_at", "nonce", "signature"):
        if type(request[key]) is not str or not request[key]:
            raise VerificationError("Invalid signed request field")
    if (outer["schema"] != "sg00.sysctl-agent-result.v1"
            or outer["server_id"] != agent_pin["id"]
            or outer["broker_server_id"] != request["server_id"]):
        raise VerificationError("Agent identity mismatch")
    _match(request, outer, ("request_id", "execution_id", "operation",
                            "parameter"))
    broker = _shape(outer["broker_result"], BROKER_FIELDS)
    if (type(broker["completed_at"]) is not str
            or not broker["completed_at"].endswith("Z")):
        raise VerificationError("Invalid broker completion timestamp")
    if broker["schema"] != "sg00.sysctl-broker-result.v1":
        raise VerificationError("Invalid broker result schema")
    _match(request, broker, ("request_id", "execution_id", "controller_id",
                             "server_id", "operation", "parameter"))
    value = _shape(broker["result"], VALUE_FIELDS)
    if (value["schema"] != "sg00.sysctl-read-value.v1"
            or value["parameter"] != request["parameter"]
            or type(value["value"]) is not int
            or value["value"] not in (0, 1)
            or value["changed"] is not False
            or value["source"] != "procfs"):
        raise VerificationError("Invalid procfs observation")
    receipt = _shape(broker["broker_receipt"], RECEIPT_FIELDS)
    if receipt["schema"] != "sg00.lynis-broker-receipt.v1":
        raise VerificationError("Invalid receipt schema")
    _match(request, receipt, ("request_id", "execution_id", "controller_id",
                              "server_id", "operation"))
    for signature in (request["signature"], outer["signature"],
                      receipt["signature"]):
        if type(signature) is not str or not signature:
            raise VerificationError("Missing signature")
    unsigned_request = {key: value for key, value in request.items()
                        if key != "signature"}
    unsigned_outer = {key: value for key, value in outer.items()
                      if key != "signature"}
    if agent_verify is None or broker_verify is None:
        try:
            from sg00.identity import verify as sg00_verify
            from sg00_lynis_broker_receipts import verify as sg00_broker_verify
        except ImportError as exc:
            raise VerificationError("SG00 verifier unavailable") from exc
        agent_verify = agent_verify or sg00_verify
        broker_verify = broker_verify or sg00_broker_verify
    assert agent_verify is not None
    assert broker_verify is not None
    try:
        authorized = agent_verify(DOMAIN + _canonical(unsigned_request),
                                  request["signature"], controller_pin)
        signed = agent_verify(_canonical(unsigned_outer), outer["signature"],
                              agent_pin)
        receipted = broker_verify(receipt, request, value, broker_pin)
    except (KeyError, TypeError, ValueError) as exc:
        raise VerificationError("Cryptographic verification failed") from exc
    if not (authorized and signed and receipted):
        raise VerificationError("Unverified signatures or broker receipt")
    return VerifiedReading(request["parameter"], value["value"],
                           request["request_id"], request["execution_id"],
                           request["server_id"])
