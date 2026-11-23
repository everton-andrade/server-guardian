"""Strict, non-executable proposal for privileged sysctl observations.

This is NOT an SG00 authorization, signed envelope, or broker operation.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

OPERATION = "SG03_SYSCTL_READ_V1"
SCHEMA_VERSION = 1
ALLOWED_KEYS = frozenset({
    "fs.protected_hardlinks",
    "fs.protected_symlinks",
})
MAX_RESPONSE_KEYS = 2


class ReadContractError(ValueError):
    """Invalid proposed request or untrusted response."""


@dataclass(frozen=True)
class ReadProposal:
    """Metadata for SG00 review, never a privileged request token."""

    schema_version: int
    operation: str
    module_id: str
    keys: tuple[str, ...]
    execution_authorized: bool = False

    def __post_init__(self) -> None:
        if type(self.schema_version) is not int or self.schema_version != 1:
            raise ReadContractError("Invalid schema version")
        if self.operation != OPERATION or self.module_id != "03":
            raise ReadContractError("Invalid operation or module")
        if type(self.execution_authorized) is not bool or self.execution_authorized:
            raise ReadContractError("Execution must not be authorized")
        if type(self.keys) is not tuple or not self.keys:
            raise ReadContractError("Keys must be a non-empty tuple")
        if len(self.keys) > MAX_RESPONSE_KEYS:
            raise ReadContractError("Too many keys")
        if any(type(key) is not str for key in self.keys):
            raise ReadContractError("Key must be a string")
        if len(set(self.keys)) != len(self.keys):
            raise ReadContractError("Duplicate key")
        if not set(self.keys).issubset(ALLOWED_KEYS):
            raise ReadContractError("Disallowed sysctl key")

    def as_dict(self) -> dict[str, Any]:
        """Return a JSON-friendly declaration for governance review."""
        return {
            "schema_version": self.schema_version,
            "operation": self.operation,
            "module_id": self.module_id,
            "keys": list(self.keys),
            "execution_authorized": False,
        }


def make_proposal(keys: tuple[str, ...] = tuple(sorted(ALLOWED_KEYS))) -> ReadProposal:
    """Construct a closed-set declaration with no side effects."""
    return ReadProposal(SCHEMA_VERSION, OPERATION, "03", keys)


def validate_observations(
    payload: Mapping[str, Any],
    requested: ReadProposal,
) -> dict[str, dict[str, str | None]]:
    """Validate *unattested* observations; do not infer broker authenticity.

    A future SG00 adapter must independently verify origin, signatures, binding,
    replay protection, and authorization *before* calling this parser.
    """
    if not isinstance(payload, dict) or set(payload) != {"observations"}:
        raise ReadContractError("Invalid response shape")
    observations = payload["observations"]
    if not isinstance(observations, dict):
        raise ReadContractError("Observations must be an object")
    if set(observations) != set(requested.keys):
        raise ReadContractError("Unexpected or missing observation")
    parsed: dict[str, dict[str, str | None]] = {}
    for key in requested.keys:
        item = observations[key]
        if not isinstance(item, dict) or set(item) != {"status", "value"}:
            raise ReadContractError("Invalid observation fields")
        status = item["status"]
        value = item["value"]
        if type(status) is not str or status not in {
            "collected", "permission_denied", "unavailable", "error"
        }:
            raise ReadContractError("Unknown observation status")
        if status == "collected":
            if type(value) is not str or value not in {"0", "1"}:
                raise ReadContractError("Invalid collected value")
        elif value is not None:
            raise ReadContractError("Non-collected observation has value")
        parsed[key] = {"status": status, "value": value}
    return parsed
