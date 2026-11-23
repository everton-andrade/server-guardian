"""Bind SG02 evidence to M00 remote signature without handling private keys.

M00 sign_remote is an externally maintained contract. A signing response alone
is never an independently verified signature or proof of authorization.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib
import re
import sys
import uuid
from pathlib import Path
from typing import Any, Callable

from .client_evidence import _load, _write_new, verify_report
from .client_final import build_final_report
from .client_report import _read_report
from .evidence_workflow import validate_output
from .evidence import canonical_bytes

HEX = re.compile(r"^[0-9a-f]{64}$")
MAX_BUNDLE_BYTES = 1024 * 1024


def digest(data: dict[str, Any]) -> str:
    """Compute SHA-256 over the canonical JSON, not source file formatting."""
    return hashlib.sha256(canonical_bytes(data)).hexdigest()


def prepare_manifest(
    before: dict[str, Any],
    after: dict[str, Any],
    evidence: dict[str, Any],
    declaration: dict[str, Any],
    report: str,
    execution_id: str,
) -> dict[str, Any]:
    """Build an unambiguous, content-addressed and versioned binding."""
    if str(uuid.UUID(execution_id)) != execution_id.lower():
        raise ValueError("Invalid canonical execution ID")
    if not verify_report(evidence, before, after):
        raise ValueError("Snapshot/evidence mismatch")
    expected_report = build_final_report(before, after, evidence, declaration)
    if report != expected_report:
        raise ValueError("Customer report mismatch")
    if before.get("root") != after.get("root"):
        raise ValueError("Snapshot roots differ")
    return {
        "schema_version": "sg02-remote-manifest-1",
        "execution_id": execution_id,
        "hash_algorithm": "sha256",
        "canonicalization": "utf8-json-sort-keys-compact-no-nan",
        "before_sha256": digest(before),
        "after_sha256": digest(after),
        "comparison_sha256": digest(evidence["comparison"]),
        "evidence_sha256": digest(evidence),
        "declaration_sha256": digest(declaration),
        "client_report_sha256": hashlib.sha256(report.encode("utf-8")).hexdigest(),
        "root": before["root"],
        "authorization_verified": False,
    }


def _m00_signer() -> Callable[..., Any]:
    """Load only the established Module 00 public API, when installed."""
    try:
        module = importlib.import_module("tools.sg02_remote")
        signer = getattr(module, "sign_remote")
        if not callable(signer):
            raise ImportError("sign_remote is not callable")
        return signer
    except (ImportError, AttributeError) as exc:
        raise RuntimeError("Module 00 remote signer unavailable") from exc


def _validate_bundle(bundle: Any) -> dict[str, Any]:
    if not isinstance(bundle, dict) or not bundle:
        raise ValueError("M00 returned no JSON signature bundle")
    encoded = canonical_bytes(bundle)
    if len(encoded) > MAX_BUNDLE_BYTES:
        raise ValueError("Signature bundle too large")
    return bundle


def sign_evidence(
    manifest: dict[str, Any],
    signer: Callable[..., Any] | None = None,
) -> dict[str, Any]:
    """Request signature; store the exact M00 response without claiming verification."""
    expected = ("before_sha256", "after_sha256", "comparison_sha256")
    if any(not HEX.fullmatch(str(manifest.get(key, ""))) for key in expected):
        raise ValueError("Invalid manifest hash")
    manifest_sha256 = digest(manifest)
    remote_sign = signer if signer is not None else _m00_signer()
    bundle = _validate_bundle(remote_sign(
        manifest["execution_id"],
        manifest_sha256,
        manifest["before_sha256"],
        manifest["after_sha256"],
        manifest["comparison_sha256"],
    ))
    return {
        "schema_version": "sg02-remote-signature-envelope-1",
        "manifest": manifest,
        "manifest_sha256": manifest_sha256,
        "module00_bundle": bundle,
        "signature_requested": True,
        "signature_verified": False,
        "authorization_verified": False,
        "verification_note": "Requires documented M00 public signature verifier",
    }


def verify_binding(
    envelope: dict[str, Any],
    manifest: dict[str, Any],
) -> bool:
    """Verify all local bindings; does NOT validate the M00 Ed25519 signature."""
    if not isinstance(envelope, dict):
        return False
    if envelope.get("schema_version") != "sg02-remote-signature-envelope-1":
        return False
    if envelope.get("authorization_verified") is not False:
        return False
    if envelope.get("signature_verified") is not False:
        return False
    if envelope.get("manifest") != manifest:
        return False
    if envelope.get("manifest_sha256") != digest(manifest):
        return False
    try:
        _validate_bundle(envelope.get("module00_bundle"))
    except (TypeError, ValueError):
        return False
    return True


def _read_inputs(args: argparse.Namespace) -> tuple[dict[str, Any], dict[str, Any]]:
    before = _load(args.before)
    after = _load(args.after)
    evidence = _load(args.evidence)
    declaration = _load(args.declaration)
    report = _read_report(args.client_report)
    manifest = prepare_manifest(
        before, after, evidence, declaration, report, args.execution_id
    )
    validate_output(Path(str(before["root"])), args.output)
    return manifest, evidence


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("sign", "check-binding"))
    for option in ("before", "after", "evidence", "declaration", "client-report", "output"):
        parser.add_argument("--" + option, type=Path, required=True)
    parser.add_argument("--execution-id", required=True)
    args = parser.parse_args()
    try:
        manifest, _ = _read_inputs(args)
        if args.action == "sign":
            # Only new, non-symlinked paths: never overwrite evidence.
            if args.output.exists() or args.output.is_symlink():
                raise FileExistsError("Evidence already exists")
            envelope = sign_evidence(manifest)
            _write_new(args.output, envelope)
            print("SG02_REMOTE_SIGN=PASS request=completed signed=unverified authorization_verified=no")
        else:
            envelope = _load(args.output)
            if not verify_binding(envelope, manifest):
                raise ValueError("Evidence binding mismatch")
            print("SG02_REMOTE_BINDING=PASS signature_verified=no authorization_verified=no")
        return 0
    except (OSError, RuntimeError, TypeError, ValueError, KeyError, OverflowError,
            UnicodeError) as exc:
        print(f"SG02_REMOTE={'SIGN' if args.action == 'sign' else 'BINDING'}=FAIL "
              f"reason={type(exc).__name__}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
