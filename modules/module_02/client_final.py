"""Deterministic customer report with unverified declaration correlation.

No signature, authorization, or causality is inferred from filenames or
Module 00 audit context. This command does not modify the audited tree.
"""

from __future__ import annotations

import argparse
import hashlib
import uuid
import sys
from pathlib import Path
from typing import Any

from .change_correlation import correlate
from .client_evidence import _load
from .client_report import _read_report, _safe_path, _save_new, build_markdown
from .evidence import canonical_bytes
from .evidence_workflow import validate_output

MAX_PATHS = 10000
MAX_REPORT_BYTES = 8 * 1024 * 1024


def build_final_report(
    before: dict[str, Any],
    after: dict[str, Any],
    evidence: dict[str, Any],
    declaration: dict[str, Any],
    context: dict[str, Any] | None = None,
) -> str:
    """Reconstruct report only from mutually consistent source documents."""
    base = build_markdown(before, after, evidence)
    correlation = correlate(evidence, before, after, declaration, context)
    groups = (
        ("Declaradas e observadas (não comprovadamente autorizadas)",
         "matches_declaration_not_authorization"),
        ("Observadas fora do escopo declarado", "undeclared_observed"),
        ("Declaradas, mas não observadas", "declared_but_not_observed"),
    )
    total = sum(
        len(items)
        for _, key in groups
        for items in correlation[key].values()
    )
    if total > MAX_PATHS:
        raise ValueError("Too many entries")
    digest = hashlib.sha256(canonical_bytes(evidence)).hexdigest()
    lines = [
        "## Correlação com escopo declarado — não é autorização",
        "",
        "**Autorização verificada:** não",
        "**Assinatura das evidências SG02:** não",
        "**Auditoria M00 associada:** "
        + ("contexto informado, sem vínculo criptográfico com SG02"
           if context is not None else "não informada"),
        f"**SHA-256 evidências SG02 (JSON canônico):** `{digest}`",
        f"**SHA-256 declaração (JSON canônico):** "
        f"`{correlation['declaration_sha256']}`",
        "",
    ]
    for title, key in groups:
        lines.extend([f"### {title}", "", "| Tipo | Caminho relativo |",
                      "|---|---|"])
        count = 0
        for category in ("created", "removed", "modified"):
            for path in correlation[key][category]:
                lines.append(f"| {category} | `{_safe_path(path)}` |")
                count += 1
        if not count:
            lines.append("| Nenhum | — |")
        lines.append("")
    lines.extend([
        "### Advertências de auditoria", "",
        f"- Entradas indeterminadas: {correlation['indeterminate_entries']}.",
        "- Caminhos de diretórios inacessíveis podem esconder entradas não enumeradas.",
        "- Correspondência com declaração não prova autorização, autoria ou execução.",
        "- O contexto de auditoria M00, quando fornecido, não assina estes snapshots.",
        "- Diferenças transitórias entre as capturas não podem ser descartadas.",
        "",
    ])
    output = base + "\n" + "\n".join(lines)
    if len(output.encode("utf-8")) > MAX_REPORT_BYTES:
        raise ValueError("Report too large")
    return output



def assert_report_matches(path: Path, content: str) -> None:
    """Reject changed reports; identify first mismatch without leaking content."""
    saved = _read_report(path)
    if saved == content:
        return
    offset = next(
        (i for i, (left, right) in enumerate(zip(saved, content))
         if left != right), min(len(saved), len(content)),
    )
    line = saved.count("\n", 0, offset) + 1
    last_line = saved.rfind("\n", 0, offset)
    column = offset - last_line
    raise ValueError(
        "Customer report mismatch "
        f"first_difference={offset} line={line} column={column} "
        f"stored_length={len(saved)} rebuilt_length={len(content)} "
        f"stored_sha256={hashlib.sha256(saved.encode('utf-8')).hexdigest()} "
        f"rebuilt_sha256={hashlib.sha256(content.encode('utf-8')).hexdigest()}"
    )


def main() -> int:
    """Create or verify a deterministic report with a single terminal status."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("create", "verify", "sign", "verify-signed"))
    for flag in ("before", "after", "evidence", "declaration", "output"):
        parser.add_argument(f"--{flag}", required=True, type=Path)
    parser.add_argument("--signed-context", type=Path)
    parser.add_argument("--signed-envelope", type=Path)
    parser.add_argument("--execution-id")
    args = parser.parse_args()
    try:
        before = _load(args.before)
        after = _load(args.after)
        evidence = _load(args.evidence)
        declaration = _load(args.declaration)
        context = _load(args.signed_context) if args.signed_context else None
        content = build_final_report(before, after, evidence, declaration, context)
        validate_output(Path(str(before["root"])), args.output)
        if args.action in ("sign", "verify-signed"):
            artifact_paths = {
                "before": args.before,
                "after": args.after,
                "evidence": args.evidence,
                "declaration": args.declaration,
                "report": args.output,
            }
            if not args.signed_envelope:
                raise ValueError("--signed-envelope is required")
            from .adapters.sg00_signing import (
                manifest_for, sign_manifest, verify_envelope,
            )
            if args.action == "sign":
                if not args.execution_id:
                    raise ValueError("--execution-id is required")
                manifest = manifest_for(
                    before, after, evidence, declaration, content,
                    args.execution_id, artifact_paths, context=context,
                )
                assert_report_matches(args.output, content)
                validate_output(Path(str(before["root"])), args.signed_envelope)
                from .client_evidence import _write_new
                envelope = sign_manifest(manifest)
                # Detect a changed input while waiting for the remote signer.
                if manifest_for(before, after, evidence, declaration, content,
                                args.execution_id, artifact_paths, context=context) != manifest:
                    raise ValueError("Evidence changed while signing")
                _write_new(args.signed_envelope, envelope)
            else:
                envelope = _load(args.signed_envelope)
                execution_id = envelope["manifest"]["execution_id"]
                manifest = manifest_for(
                    before, after, evidence, declaration, content,
                    execution_id, artifact_paths, context=context,
                )
                if args.execution_id and args.execution_id != execution_id:
                    raise ValueError("Unexpected execution ID")
                assert_report_matches(args.output, content)
                if not verify_envelope(envelope, manifest):
                    raise ValueError("Invalid signature or artifact binding")
            print("SG02_SIGNED_REPORT=PASS signed=yes authorization_verified=no")
            return 0
        if args.action == "create":
            _save_new(args.output, content)
        elif _read_report(args.output) != content:
            print("SG02_FINAL_REPORT=FAIL reason=mismatch")
            return 1
        result = correlate(evidence, before, after, declaration, context)
        undeclared = sum(len(v) for v in result["undeclared_observed"].values())
        print(f"SG02_FINAL_REPORT=PASS coverage={result['status']} "
              f"undeclared={undeclared} authorized=no signed=no")
        return 0
    except (OSError, ValueError, TypeError, KeyError, OverflowError,
            UnicodeError) as error:
        detail = str(error).replace("\n", " ")[:180]
        print(f"SG02_FINAL_REPORT=FAIL reason={type(error).__name__} "
              f"detail={detail!r}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
