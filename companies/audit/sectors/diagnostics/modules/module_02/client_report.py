"""Human-readable unsigned report from independently verified SG02 evidence.

The report is generated on the controller from existing snapshots. It does not
assert change attribution or signed authenticity.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from typing import Any

from .client_evidence import _load, verify_report
from .comparison import compare_manifests

MAX_MARKDOWN_BYTES = 8 * 1024 * 1024
MAX_LISTED_PATHS = 10000
CATEGORIES = ("created", "removed", "modified", "indeterminate")


def _safe_path(value: str) -> str:
    """Escape untrusted filenames for inclusion in Markdown table cells."""
    if not isinstance(value, str):
        raise ValueError("Invalid path")
    if any(ord(char) < 32 or ord(char) == 127 for char in value):
        raise ValueError("Control characters in path")
    return value.replace("\\", "\\\\").replace("|", "\\|").replace("`", "\\`")


def build_markdown(
    before: dict[str, Any], after: dict[str, Any], evidence: dict[str, Any],
) -> str:
    """Recompute and cross-check all source evidence before rendering."""
    if not verify_report(evidence, before, after):
        raise ValueError("Evidence does not match original snapshots")
    comparison = compare_manifests(before, after)
    assurance = evidence["assurance"]
    counts = comparison["counts"]
    if sum(len(comparison["changes"][key]) for key in CATEGORIES) > MAX_LISTED_PATHS:
        raise ValueError("Too many paths to render safely")
    status = assurance["status"]
    root = _safe_path(comparison["root"])
    lines = [
        "# Server Guardian — Relatório de integridade de arquivos",
        "",
        f"**Escopo:** `{root}`",
        f"**Estado da cobertura:** {status}",
        "**Assinatura digital:** não (evidência local não assinada)",
        "**Autoria das alterações:** não determinada",
        "",
        "## Resumo de comparação",
        "",
        "| Categoria | Entradas |",
        "|---|---:|",
        f"| Sem diferenças observadas | {counts['unchanged']} |",
        f"| Criadas | {counts['created']} |",
        f"| Removidas | {counts['removed']} |",
        f"| Modificadas | {counts['modified']} |",
        f"| Indeterminadas (registros observados) | {counts['indeterminate']} |",
        f"| Erros na travessia, antes | {assurance['unreadable_directories_before']} |",
        f"| Erros na travessia, depois | {assurance['unreadable_directories_after']} |",
        "",
        "## Integridade das fontes",
        "",
        f"- SHA-256 do snapshot anterior (JSON canônico): `{evidence['before']['sha256']}`",
        f"- SHA-256 do snapshot posterior (JSON canônico): `{evidence['after']['sha256']}`",
        "- Evidência validada contra ambos os snapshots: sim.",
        "",
        "## Arquivos e entradas com diferenças ou incerteza",
        "",
        "| Classificação | Caminho relativo ao escopo |",
        "|---|---|",
    ]
    for key in CATEGORIES:
        for path in comparison["changes"][key]:
            lines.append(f"| {key} | `{_safe_path(path)}` |")
    if not any(comparison["changes"][key] for key in CATEGORIES):
        lines.append("| Nenhuma diferença identificada nos registros comparáveis | — |")
    lines.extend([
        "",
        "## Limitações e interpretação",
        "",
        "- Os resultados referem-se apenas aos instantes das duas capturas.",
        "- Diretórios inacessíveis podem conter arquivos não enumerados: sua quantidade é desconhecida.",
        "- Ausência de diferenças não prova que nenhum arquivo mudou temporariamente.",
        "- Uma alteração observada não comprova quem a realizou nem se foi autorizada.",
        "- Os hashes identificam os snapshots fornecidos; não substituem uma assinatura digital.",
        "- A execução privilegiada não comprova ausência de alterações fora do escopo medido.",
        "",
    ])
    output = "\n".join(lines)
    if len(output.encode("utf-8")) > MAX_MARKDOWN_BYTES:
        raise ValueError("Report exceeds size limit")
    return output


def _read_report(path: Path) -> str:
    """Refuse non-regular files, symlinks and oversized reports."""
    import stat
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) |
                 getattr(os, "O_NONBLOCK", 0))
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError("Report is not a regular file")
        with os.fdopen(os.dup(fd), "rb") as stream:
            data = stream.read(MAX_MARKDOWN_BYTES + 1)
        if len(data) > MAX_MARKDOWN_BYTES:
            raise ValueError("Report exceeds size limit")
        return data.decode("utf-8")
    finally:
        os.close(fd)


def _save_new(path: Path, content: str) -> None:
    """Create output exclusively with private permissions; never overwrite."""
    # Destination safety is validated by main() before calling this helper.
    encoded = content.encode("utf-8")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(encoded)
    except BaseException:
        path.unlink(missing_ok=True)
        raise


def main() -> int:
    """Create or verify a human-readable report with minimal final output."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("create", "verify"))
    parser.add_argument("--before", type=Path, required=True)
    parser.add_argument("--after", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        from .evidence_workflow import validate_output
        before, after, evidence = (_load(args.before), _load(args.after),
                                   _load(args.evidence))
        output = build_markdown(before, after, evidence)
        validate_output(Path(str(before["root"])), args.output)
        if args.action == "create":
            _save_new(args.output, output)
        elif _read_report(args.output) != output:
            print("SG02_CLIENT_REPORT=FAIL reason=mismatch")
            return 1
        status = evidence["assurance"]["status"]
        changes = sum(evidence["comparison"]["counts"][key]
                      for key in ("created", "removed", "modified"))
        print(f"SG02_CLIENT_REPORT=PASS coverage={status} changes={changes} signed=no")
        return 0
    except (OSError, ValueError, TypeError, KeyError, UnicodeError) as error:
        print(f"SG02_CLIENT_REPORT=FAIL reason={type(error).__name__}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
