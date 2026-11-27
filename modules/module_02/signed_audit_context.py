"""Verify Module 00 audit receipts and correlate them with unsigned SG02 data.

This module never signs SG02 snapshots, invokes SSH or modifies system state.
"""

from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path
from typing import Any

from .client_evidence import _load, _write_new, verify_report
from .evidence import canonical_bytes


def verify_audit_context(
    request_doc: dict[str, Any],
    response_doc: dict[str, Any],
    agent_public: dict[str, str],
    controller_public: dict[str, str],
    client_evidence: dict[str, Any],
    before: dict[str, Any],
    after: dict[str, Any],
) -> dict[str, Any]:
    """Fail closed for unsigned or mismatched M00 audits.

    SG02 evidence is linked in a *local context document*, not covered by
    the Agent's Ed25519 signature. This distinction is never suppressed.
    """
    from server_guardian_core.canonical import canonical_json
    from server_guardian_core.models import RequestEnvelope
    from sg00.identity import verify as verify_signature
    from sg00.security import RejectedRequest, verify_response

    if not verify_report(client_evidence, before, after):
        raise ValueError("SG02 evidence does not match snapshots")
    request = RequestEnvelope.model_validate_json(canonical_bytes(request_doc), strict=True)
    if request.operation.value != "audit" or request.profile != "general":
        raise ValueError("Not a supported signed audit request")
    if request.parameters:
        raise ValueError("Audit request contains unsupported parameters")
    if str(request.controller_id) != controller_public.get("id"):
        raise ValueError("Controller identity mismatch")
    if str(request.server_id) != agent_public.get("id"):
        raise ValueError("Agent identity mismatch")
    if not verify_signature(
        canonical_json(request, omit_signature=True),
        request.signature,
        controller_public,
    ):
        raise ValueError("Invalid controller signature")
    try:
        response = verify_response(canonical_bytes(response_doc), request, agent_public)
    except RejectedRequest as error:
        raise ValueError("Module 00 audit signature invalid") from error
    signed = response["result"]["evidence_manifest"]
    return {
        "schema_version": "sg02-audit-context-1",
        "verified_module00_audit": True,
        "module00_request_id": str(request.request_id),
        "module00_server_id": str(request.server_id),
        "module00_manifest_hash": response["evidence_manifest_hash"],
        "module00_manifest_sequence": signed["sequence"],
        "module00_response_sha256": hashlib.sha256(
            canonical_bytes(response_doc)
        ).hexdigest(),
        "sg02_evidence_sha256": hashlib.sha256(
            canonical_bytes(client_evidence)
        ).hexdigest(),
        "sg02_before_sha256": client_evidence["before"]["sha256"],
        "sg02_after_sha256": client_evidence["after"]["sha256"],
        "sg02_signature_status": "unsigned",
        "binding_status": "context_only_not_signed",
        "change_authorization_status": "not_verified",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify M00 signed audit and SG02 context")
    parser.add_argument("--request", type=Path, required=True)
    parser.add_argument("--response", type=Path, required=True)
    parser.add_argument("--agent-public", type=Path, required=True)
    parser.add_argument("--controller-public", type=Path, required=True)
    parser.add_argument("--before", type=Path, required=True)
    parser.add_argument("--after", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        context = verify_audit_context(
            _load(args.request), _load(args.response),
            _load(args.agent_public), _load(args.controller_public),
            _load(args.evidence), _load(args.before), _load(args.after),
        )
        _write_new(args.output, context)
        print("SG02_SIGNED_AUDIT=PASS m00_verified=yes sg02_signed=no binding=context_only")
        return 0
    except (ImportError, OSError, ValueError, TypeError, KeyError) as error:
        print(f"SG02_SIGNED_AUDIT=FAIL reason={type(error).__name__}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
