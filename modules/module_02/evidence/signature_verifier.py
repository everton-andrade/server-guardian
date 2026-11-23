"""Independent M00 Ed25519 verification using pinned Agent public identity."""
from __future__ import annotations

import importlib
import re
from typing import Any

HEX = re.compile(r"[a-f0-9]{64}\Z")
FIELDS = ("execution_id", "manifest_sha256", "before_sha256",
          "after_sha256", "comparison_sha256")


def verify_signed_bundle(
    bundle: dict[str, Any],
    manifest: dict[str, Any],
    manifest_sha256: str,
    public_identity: dict[str, str] | None = None,
) -> bool:
    """Verify signature and exact record bindings, never infer authorization."""
    try:
        if not isinstance(bundle, dict) or not isinstance(manifest, dict):
            return False
        if not HEX.fullmatch(manifest_sha256):
            return False
        record = bundle["record"]
        if not isinstance(record, dict):
            return False
        expected = {"execution_id": manifest["execution_id"],
                    "manifest_sha256": manifest_sha256,
                    "before_sha256": manifest["before_sha256"],
                    "after_sha256": manifest["after_sha256"],
                    "comparison_sha256": manifest["comparison_sha256"]}
        if any(not isinstance(expected[key], str) for key in FIELDS):
            return False
        if any(record.get(key) != value for key, value in expected.items()):
            return False
        server_id = record.get("server_id")
        if not isinstance(server_id, str) or not server_id:
            return False
        expected["server_id"] = server_id
        bridge = importlib.import_module("sg00.sg02_bridge")
        if public_identity is None:
            identity = importlib.import_module("sg00.identity")
            paths = importlib.import_module("tools.p1_lab")
            public_identity = identity.read_public(paths.AGENT_DOC, "agent")
        if server_id != public_identity["id"]:
            return False
        return bridge.verify_evidence(bundle, public_identity, expected) is True
    except (ImportError, AttributeError, KeyError, TypeError, ValueError,
            OSError):
        return False
