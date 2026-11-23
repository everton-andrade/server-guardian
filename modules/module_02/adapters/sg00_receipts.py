"""Future real-execution receipt boundary, deliberately fail closed.

The only currently homologated SG00 broker receipts refer to lab fixtures.
Until SG00 publishes a real-execution receipt contract and verifier, these
receipts cannot establish authorization for SG02 observed file changes.
"""
from __future__ import annotations

from typing import Any


class ReceiptUnavailable(ValueError):
    """No validated real-system authorization receipt is available."""


def classify_receipt(receipt: dict[str, Any] | None) -> dict[str, Any]:
    """Return an explicit non-authorization classification, never assume trust.

    No caller-provided `verified` boolean can substitute for cryptographic
    identity, server/execution binding and operation-level verification.
    """
    if receipt is not None and not isinstance(receipt, dict):
        raise TypeError("Receipt must be an object")
    if receipt is None:
        reason = "no_receipt"
    elif receipt.get("fixture_only") is True:
        reason = "fixture_not_real_execution"
    else:
        reason = "real_receipt_contract_not_available"
    return {
        "schema_version": "sg02-receipt-status-1",
        "authorization_verified": False,
        "status": "unverified",
        "reason": reason,
        "authorization_id": None,
        "transaction_id": None,
        "server_id": None,
        "execution_id": None,
        "scope_verified": False,
        "before_after_verified": False,
        "issuer_verified": False,
    }


def require_real_authorization(receipt: dict[str, Any] | None) -> None:
    """Reject fixture, missing and unverifiable receipts for real changes."""
    state = classify_receipt(receipt)
    raise ReceiptUnavailable(state["reason"])
