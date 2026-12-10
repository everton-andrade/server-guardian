"""Versioned, fail-closed SG00 Lynis operation contracts (no I/O)."""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any
from uuid import UUID


class LynisOperation(str, Enum):
    INSPECT = "audit.lynis.inspect"
    INSTALL = "package.install.lynis"
    RUN = "audit.lynis.run"


class ContractError(ValueError):
    """Invalid Lynis operation request."""


@dataclass(frozen=True)
class LynisIntent:
    """Validated intent; NOT a privilege grant or authorization receipt."""

    operation: LynisOperation
    request_id: str
    server_id: str
    controller_id: str
    approved_install: bool


def canonical_uuid(value: Any) -> str:
    """Accept only a canonical UUID, never a permissive UUID alias."""
    if type(value) is not str:
        raise ContractError("Identifier must be a string")
    try:
        canonical = str(UUID(value))
    except (ValueError, AttributeError) as exc:
        raise ContractError("Invalid UUID") from exc
    if value != canonical:
        raise ContractError("Noncanonical UUID")
    return value


def parse_intent(document: Any) -> LynisIntent:
    """Validate shape and explicit installation consent.

    A successful result here MUST NOT authorize a privileged operation.
    Broker authentication, signature, nonce, expiry, and scope are separate.
    """
    fields = {"schema", "operation", "request_id", "server_id",
              "controller_id", "approved_install"}
    if not isinstance(document, dict) or set(document) != fields:
        raise ContractError("Unexpected request fields")
    if type(document["schema"]) is not int or document["schema"] != 1:
        raise ContractError("Unsupported request schema")
    try:
        operation = LynisOperation(document["operation"])
    except (ValueError, TypeError) as exc:
        raise ContractError("Unknown Lynis operation") from exc
    approved = document["approved_install"]
    if type(approved) is not bool:
        raise ContractError("Consent must be a boolean")
    if operation is LynisOperation.INSTALL and not approved:
        raise ContractError("Installation not approved")
    if operation is not LynisOperation.INSTALL and approved:
        raise ContractError("Unexpected installation approval")
    return LynisIntent(
        operation=operation,
        request_id=canonical_uuid(document["request_id"]),
        server_id=canonical_uuid(document["server_id"]),
        controller_id=canonical_uuid(document["controller_id"]),
        approved_install=approved,
    )
