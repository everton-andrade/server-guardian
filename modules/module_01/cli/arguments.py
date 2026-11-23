"""Stable command-line arguments and fixture paths."""
from __future__ import annotations

import argparse
from pathlib import Path

DEFAULT_LYNIS = Path(__file__).resolve().parent.parent / "fixtures" / "lynis.json"

DEFAULT_INVENTORY = Path(__file__).resolve().parent.parent / "fixtures" / "inventory.json"

DEFAULT_SECURITY = Path(__file__).resolve().parent.parent / "fixtures" / "security.json"

DEFAULT_BEFORE = Path(__file__).resolve().parent.parent / "fixtures" / "security_before.json"
DEFAULT_AFTER = Path(__file__).resolve().parent.parent / "fixtures" / "security_after.json"
DEFAULT_HISTORY = Path(__file__).resolve().parent.parent / "fixtures" / "history.json"

DEFAULT_LICENSE = Path(__file__).resolve().parent.parent / "fixtures" / "license.json"

DEFAULT_FIXTURE = Path(__file__).resolve().parent.parent / "fixtures" / "dashboard.json"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="server-guardian-ui")
    parser.add_argument("--fixture", type=Path, default=DEFAULT_FIXTURE)
    parser.add_argument("--inventory-json", type=Path, default=None,
                        help="Read a pre-existing SG02 inventory JSON (not authenticated)")
    parser.add_argument("--inventory-only", action="store_true",
                        help="Print inventory rather than dashboard and exit")
    parser.add_argument("--security-json", type=Path, default=None,
                        help="Pre-existing SG01 security presentation JSON (not authenticated)")
    parser.add_argument("--security-only", action="store_true",
                        help="Print risks and Hardening Index and exit")
    parser.add_argument("--before-json", type=Path, default=None,
                        help="Pre-existing SG01 security JSON before snapshot")
    parser.add_argument("--after-json", type=Path, default=None,
                        help="Pre-existing SG01 security JSON after snapshot")
    parser.add_argument("--comparison-only", action="store_true")
    parser.add_argument("--history-json", type=Path, default=None,
                        help="Pre-existing SG01 operation history JSON")
    parser.add_argument("--history-only", action="store_true")
    parser.add_argument("--license-json", type=Path, default=None,
                        help="Pre-existing SG01 license display JSON (not authenticated)")
    parser.add_argument("--license-only", action="store_true")
    parser.add_argument("--export-json", type=Path, default=None,
                        help="Write presentation-only JSON and SHA-256 sidecar, without overwrite")
    parser.add_argument("--lynis-json", type=Path, default=None,
                        help="SG01 Lynis presentation JSON; NOT raw SG07 output")
    parser.add_argument("--lynis-only", action="store_true")
    parser.add_argument("--sg07-analysis-json", type=Path, default=None,
                        help="Import provisional SG07 analysis summary; NOT verified")
    parser.add_argument("--sg07-analysis-only", action="store_true")
    parser.add_argument("--evidence-status-json", type=Path, default=None,
                        help="External verification declarations (NOT authenticated)")
    parser.add_argument("--evidence-status-only", action="store_true")
    parser.add_argument("--verification-result-json", type=Path, default=None,
                        help="External verifier declaration; not authenticated")
    parser.add_argument("--verification-result-only", action="store_true")
    parser.add_argument("--audit-overview", action="store_true",
                        help="Consolidate SG02, SG07 and evidence declarations read-only")
    parser.add_argument("--e2e-plan", action="store_true",
                        help="Read-only E2E checklist; never invokes operations")
    parser.add_argument("--integration-check", action="store_true",
                        help="Classify readiness; DOES NOT run a real E2E")
    parser.add_argument("--read-only-e2e", action="store_true",
                        help="Smoke-check SG02 and Lynis JSON presentation only")
    parser.add_argument("--sg02-summary", action="store_true",
                        help="Show reported SG02 collection coverage; no signature verification")
    parser.add_argument("--self-check", action="store_true",
                        help="Validate packaged SG01 fixtures and renderers")
    parser.add_argument("--audit-session", action="store_true",
                        help="Import SG02 + SG07 JSON files for display only")
    parser.add_argument("--source-contract-json", type=Path, default=None,
                        help="Versioned SG01 presentation contract; no trust implied")
    parser.add_argument("--source-contract-only", action="store_true",
                        help="Display contract without executing collectors")
    parser.add_argument("--live-preflight", action="store_true",
                        help="Validate supplied native SG02 / provisional SG07 JSON; no execution")
    parser.add_argument("--no-color", action="store_true")
    parser.add_argument("--non-interactive", action="store_true")
    return parser
