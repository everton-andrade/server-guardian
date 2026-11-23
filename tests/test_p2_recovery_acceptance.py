"""Isolated coordinator checks: no VM or root privileges required."""
from __future__ import annotations

from unittest.mock import patch

import pytest
from tools import p2_recovery_acceptance as recovery


def test_refuse_unresolved_before_prepare() -> None:
    with patch.object(recovery, "signed_operation", return_value={"unresolved": ["x"]}):
        with pytest.raises(RuntimeError, match="manual review"):
            recovery.require_clean("server", {"id": "agent"})


def test_rollback_needs_state_and_checksum() -> None:
    with patch.object(recovery, "signed_operation", return_value={"status": "success"}):
        with pytest.raises(RuntimeError, match="Unexpected recovery state"):
            recovery.verify_rolled_back("server", {"id": "agent"}, "tx", "hash")


def test_rollback_rejects_hash_mismatch() -> None:
    with patch.object(recovery, "signed_operation", return_value={"status": "rolled_back"}), \
            patch.object(recovery, "remote_sha256", return_value="different"):
        with pytest.raises(RuntimeError, match="SHA-256"):
            recovery.verify_rolled_back("server", {"id": "agent"}, "tx", "expected")
