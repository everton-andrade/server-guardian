"""Tests for release gating without invoking real developer tools."""
from argparse import Namespace
from pathlib import Path
from unittest.mock import patch

from modules.module_03.release_gate import evaluate


def _args() -> Namespace:
    return Namespace(baseline=None, exchanges=None, agent_pin=None,
                     broker_pin=None, controller_pin=None,
                     server_id=None, archive_dir=None)


def test_missing_evidence_blocks_release() -> None:
    with patch("modules.module_03.release_gate._static_tools", return_value={
        "pytest": True, "flake8": True,
    }), patch("modules.module_03.release_gate._run", return_value=True):
        report = evaluate(Path("."), _args())
    assert report["e2e"] == "BLOCKED_SIGNED_EVIDENCE_MISSING"


def test_missing_static_analyzer_blocks_release() -> None:
    with patch("modules.module_03.release_gate._static_tools", return_value={
        "pytest": True, "flake8": False,
    }), patch("modules.module_03.release_gate._run", return_value=True):
        report = evaluate(Path("."), _args())
    assert report["flake8"] == "BLOCKED_TOOL_MISSING"


def test_failed_tool_never_becomes_pass() -> None:
    with patch("modules.module_03.release_gate._static_tools", return_value={
        "pytest": True, "flake8": True,
    }), patch("modules.module_03.release_gate._run", return_value=False):
        report = evaluate(Path("."), _args())
    assert all(report[name] == "FAIL" for name in ("pytest", "flake8"))
