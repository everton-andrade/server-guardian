"""Conservatively correlate observed changes with declared expected paths.

A path declaration is not an authorization token and never implies authorship.
"""

from __future__ import annotations

import argparse
import hashlib
import re
import sys
from pathlib import Path
from typing import Any

from .client_evidence import _load, _write_new, verify_report
from .evidence import canonical_bytes

SHA256 = re.compile(r"^[0-9a-f]{64}$")
CHANGES = ("created", "removed", "modified")


def validate_declaration(declaration: dict[str, Any]) -> dict[str, set[str]]:
    """Only accept exact relative paths, never globs or traversal."""
    if set(declaration) != {"schema_version", "expected_changes"}:
        raise ValueError("Unexpected declaration schema")
    if declaration["schema_version"] != "sg02-expected-changes-1":
        raise ValueError("Unsupported declaration version")
    changes = declaration["expected_changes"]
    if not isinstance(changes, dict) or set(changes) != set(CHANGES):
        raise ValueError("Expected changes require all categories")
    result: dict[str, set[str]] = {}
    total = 0
    for category in CHANGES:
        names = changes[category]
        if not isinstance(names, list) or len(names) > 10000:
            raise ValueError("Invalid declared paths")
        if not all(isinstance(name, str) for name in names):
            raise ValueError("Invalid path type")
        if len(names) != len(set(names)):
            raise ValueError("Duplicate expected path")
        for name in names:
            segments = name.split("/")
            if (not name or name.startswith("/") or "\\" in name
                    or any(segment in ("", ".", "..") for segment in segments)
                    or any(ord(char) < 32 or ord(char) == 127 for char in name)
                    or len(name) > 4096):
                raise ValueError("Unsafe expected path")
        result[category] = set(names)
        total += len(names)
    if total > 10000:
        raise ValueError("Too many expected paths")
    return result


def correlate(
    evidence: dict[str, Any], before: dict[str, Any], after: dict[str, Any],
    declaration: dict[str, Any], signed_context: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Report observed matches; never label declared matches 'authorized'."""
    if not verify_report(evidence, before, after):
        raise ValueError("Evidence mismatch")
    expected = validate_declaration(declaration)
    if signed_context is not None:
        if (signed_context.get("schema_version") != "sg02-audit-context-1"
                or signed_context.get("verified_module00_audit") is not True
                or signed_context.get("sg02_evidence_sha256") != hashlib.sha256(
                    canonical_bytes(evidence)
                ).hexdigest()
                or not isinstance(signed_context.get("module00_manifest_hash"), str)
                or not SHA256.fullmatch(signed_context["module00_manifest_hash"])
                or signed_context.get("binding_status") != "context_only_not_signed"
                or signed_context.get("sg02_signature_status") != "unsigned"):
            raise ValueError("Audit context is inconsistent")
    observed = evidence["comparison"]["changes"]
    matched: dict[str, list[str]] = {}
    unexpected: dict[str, list[str]] = {}
    unobserved: dict[str, list[str]] = {}
    for category in CHANGES:
        current = set(observed[category])
        matched[category] = sorted(current & expected[category])
        unexpected[category] = sorted(current - expected[category])
        unobserved[category] = sorted(expected[category] - current)
    indeterminate = evidence["comparison"]["counts"]["indeterminate"]
    status = evidence["assurance"]["status"]
    if status not in {"PASS", "PARTIAL", "DRIFT"}:
        raise ValueError("Invalid assurance status")
    return {
        "schema_version": "sg02-change-correlation-1",
        "status": status,
        "declaration_sha256": hashlib.sha256(
            canonical_bytes(declaration)
        ).hexdigest(),
        "evidence_sha256": hashlib.sha256(canonical_bytes(evidence)).hexdigest(),
        "signed_audit_context_present": signed_context is not None,
        "signed_sg02_evidence": False,
        "authorization_verified": False,
        "matches_declaration_not_authorization": matched,
        "undeclared_observed": unexpected,
        "declared_but_not_observed": unobserved,
        "indeterminate_entries": indeterminate,
        "statement": (
            "Declarative match is not evidence of approval or authorship. "
            "Module 00 audit signatures do not cover SG02 snapshots."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Compare SG02 differences to declared scope")
    parser.add_argument("--before", type=Path, required=True)
    parser.add_argument("--after", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--declaration", type=Path, required=True)
    parser.add_argument("--signed-context", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        report = correlate(
            _load(args.evidence), _load(args.before), _load(args.after),
            _load(args.declaration),
            _load(args.signed_context) if args.signed_context else None,
        )
        _write_new(args.output, report)
        unexpected = sum(len(v) for v in report["undeclared_observed"].values())
        print(f"SG02_CORRELATION={report['status']} undeclared={unexpected} "
              "authorization_verified=no signed_sg02=no")
        return 0
    except (OSError, ValueError, TypeError, KeyError, OverflowError) as error:
        print(f"SG02_CORRELATION=FAIL reason={type(error).__name__}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
