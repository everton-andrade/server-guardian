"""Controller-only M00 signer adapter; no private keys are handled here."""
from __future__ import annotations

import importlib
import importlib.util
from pathlib import Path
from typing import Any, Callable

from modules.module_02.evidence import canonical_bytes

MODULE_ROOT = Path(__file__).resolve().parents[1]


def _load_helper(name: str) -> Any:
    """Load standalone helpers without shadowing existing evidence.py."""
    path = MODULE_ROOT / "evidence" / (name + ".py")
    spec = importlib.util.spec_from_file_location("_sg02_" + name, path)
    if spec is None or spec.loader is None:
        raise ImportError("SG02 evidence helper is unavailable")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def manifest_for(
    before: dict[str, Any], after: dict[str, Any],
    evidence: dict[str, Any], declaration: dict[str, Any],
    report: str, execution_id: str,
    artifact_paths: dict[str, Path] | None = None,
    context: dict[str, Any] | None = None,
) -> dict[str, Any]:
    helper = _load_helper("signed_manifest")
    return helper.build_manifest(
        before, after, evidence, declaration, report, execution_id,
        (helper.stored_hashes(artifact_paths)
         if artifact_paths is not None else None),
        context=context,
    )


def digest(payload: dict[str, Any]) -> str:
    return _load_helper("signed_manifest").sha256(payload)


def verify_envelope(
    envelope: dict[str, Any], manifest: dict[str, Any],
    public_identity: dict[str, str] | None = None,
) -> bool:
    """Recompute the stored manifest and validate M00 signature locally."""
    try:
        if not isinstance(envelope, dict):
            return False
        if envelope.get("schema_version") != "sg02-verified-signature-1":
            return False
        if envelope.get("manifest") != manifest:
            return False
        if envelope.get("manifest_sha256") != digest(manifest):
            return False
        if envelope.get("authorization_verified") is not False:
            return False
        bundle = envelope["module00_bundle"]
        if len(canonical_bytes(bundle)) > 65536:
            return False
        return _load_helper("signature_verifier").verify_signed_bundle(
            bundle, manifest, envelope["manifest_sha256"], public_identity
        )
    except (OSError, TypeError, ValueError, KeyError, ImportError):
        return False


def sign_manifest(
    manifest: dict[str, Any],
    signer: Callable[..., dict[str, Any]] | None = None,
    public_identity: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Fail closed when signing is requested but cannot be verified."""
    if signer is None:
        signer = importlib.import_module("tools.sg02_remote").sign_remote
    manifest_hash = digest(manifest)
    bundle = signer(
        manifest["execution_id"], manifest_hash,
        manifest["before_sha256"], manifest["after_sha256"],
        manifest["comparison_sha256"],
    )
    envelope = {
        "schema_version": "sg02-verified-signature-1",
        "manifest": manifest,
        "manifest_sha256": manifest_hash,
        "module00_bundle": bundle,
        "authorization_verified": False,
    }
    if not verify_envelope(envelope, manifest, public_identity):
        raise ValueError("Unverifiable remote signature")
    return envelope
