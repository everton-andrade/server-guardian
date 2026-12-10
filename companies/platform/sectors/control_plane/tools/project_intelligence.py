"""Read-only context routing and deterministic explanation; no model required."""

import argparse
import ast
import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "intelligence/pilot.json"
GENERATED = ROOT / "docs/generated/PILOTO.md"


def read(path):
    resolved = (ROOT / path).resolve()
    if not resolved.is_relative_to(ROOT):
        raise ValueError("Path outside repository")
    from holding.layout import implementation
    return implementation(resolved,ROOT).read_text()


def catalog():
    data = json.loads(CATALOG.read_text())
    if data["schema_version"] != 1:
        raise ValueError("Unknown catalog schema")
    for component in data["components"].values():
        for path in paths(component):
            read(path)
        for dependency in component["depends_on"]:
            if dependency not in data["components"]:
                raise ValueError("Unknown dependency")
    return data


def paths(component):
    return (
        [component["contract"]]
        + component["sources"]
        + component["tests"]
        + component["guides"]
    )


def symbols(source):
    if not source.endswith(".py"):
        return []
    tree = ast.parse(read(source))
    return [
        node.name
        for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
    ]


def context(name, include_source=False):
    data = catalog()
    component = data["components"][name]
    relevant = {name}
    pending = [name]
    while pending:
        current = pending.pop()
        for dependency in data['components'][current]['depends_on']:
            if dependency not in relevant:
                relevant.add(dependency);pending.append(dependency)
    files = []
    for path in dict.fromkeys(p for key in sorted(relevant) for p in paths(data['components'][key])):
        body = read(path)
        from holding.layout import implementation
        item = dict(
            hash_scope="implementation bytes",
            implementation=str(implementation(path,ROOT).relative_to(ROOT)),
            path=path,
            sha256=hashlib.sha256(body.encode()).hexdigest(),
            bytes=len(body.encode()),
            symbols=symbols(path),
        )
        if include_source:
            item["source"] = body
        files.append(item)
    return dict(
        schema_version=1,
        component=name,
        purpose=component["purpose"],
        contract=json.loads(read(component["contract"])),
        invariants=data["invariants"],
        validation=component["validation"],
        dependencies=component["depends_on"],
        files=files,
        scope="Curated pilot; dependencies route context, not mandatory runtime dependencies or a complete call graph. "
        "Re-read current files before editing; hashes detect changes.",
    )


def impact(path):
    path = Path(path)
    if path.is_absolute():
        path = path.resolve().relative_to(ROOT)
    from holding.layout import logical_path
    normalized = logical_path(path,ROOT)
    data = catalog()["components"]
    direct = sorted(k for k, v in data.items() if normalized in paths(v))
    affected = set(direct)
    while True:
        expanded = affected | {
            k for k, v in data.items() if affected.intersection(v["depends_on"])
        }
        if expanded == affected:
            break
        affected = expanded
    return dict(
        path=normalized,
        direct=direct,
        affected=sorted(affected),
        coverage="curated" if direct else "unmapped",
        tests=sorted({p for k in affected for p in data[k]["tests"]}),
        limitation="Static catalog only; unmapped never means no impact.",
    )


def explain(data):
    if not isinstance(data, dict):
        raise ValueError("Evidence must be an object")
    # Explain declared observations, never independently authenticate evidence.
    result = dict(
        schema_version=1,
        authenticated=False,
        notice="Leitura do arquivo informado; assinaturas não foram verificadas por este explicador.",
        observations=[],
    )
    observations = result["observations"]
    if data.get("schema_version") == 1 and isinstance(data.get("checks"), list):
        checks = data["checks"]
        valid = bool(checks) and all(
            isinstance(c, dict)
            and c.get("status") in ("passed", "failed", "inconclusive")
            for c in checks
        )
        passed = valid and all(c["status"] == "passed" for c in checks)
        consistent = valid and data.get("status") == ("passed" if passed else "failed")
        result["status"] = (
            "reported_passed"
            if consistent and passed
            else ("reported_failure" if consistent else "inconsistent")
        )
        observations.append(
            dict(
                pointer="/checks",
                text=(
                    "Todas as verificações fornecidas registram aprovação."
                    if consistent and passed
                    else (
                        "Há falha ou resultado inconclusivo."
                        if consistent
                        else "Relatório inválido ou inconsistente; não aprovar."
                    )
                ),
            )
        )
    elif isinstance(data.get("steps"), list) and isinstance(data.get("plan"), dict):
        result["status"] = "reported_batch"
        labels = {
            "queued": "permaneceu na fila",
            "restored": "tem recuperação registrada como restaurada",
            "pending_reboot": "aguarda verificação após reboot",
            "verified_after_reboot": "tem verificação registrada após reboot",
            "pending_recovery_reboot": "aguarda reboot de recuperação",
            "manual_intervention": "exige intervenção manual",
            "verified": "tem verificação registrada",
        }
        if not data["steps"] or any(not isinstance(s, dict) for s in data["steps"]):
            raise ValueError("Empty batch")
        for index, step in enumerate(data["steps"]):
            state = step.get("status")
            text = labels.get(state, "tem estado não reconhecido; exige revisão")
            name = "".join(
                c for c in str(step.get("target", "?"))[:80] if c.isprintable()
            )
            observations.append(
                dict(pointer=f"/steps/{index}/status", text=f"{name}: {text}.")
            )
        if any(step.get("status") not in labels for step in data["steps"]):
            result["status"] = "unsupported"
    else:
        raise ValueError("Unsupported evidence format")
    return result


def docs():
    data = catalog()
    lines = [
        "# Piloto de contexto e explicação",
        "",
        "Gerado por `python3 guardian-dev.py docs`. Não editar manualmente.",
        "",
        "O código permanece legível; a economia vem de selecionar contexto. "
        "Nenhuma configuração de segurança é alterada por estes comandos.",
        "",
        "## Uso",
        "",
        "```bash",
        "python3 guardian-dev.py contexto SG-03-KPTR",
        "python3 guardian-dev.py contexto api-check --source",
        "python3 guardian-dev.py impacto tools/application_probe.py",
        "python3 guardian-dev.py explicar resultado.json",
        "python3 guardian-dev.py medir",
        "python3 guardian-dev.py docs --check",
        "```",
        "",
        "O modo compacto contém contratos, caminhos, símbolos e hashes. --source inclui "
        "o conteúdo atual de todos os arquivos selecionados. Leia dependências adicionais "
        "quando necessário; o catálogo não cobre todo o projeto.",
        "",
        "Explicações usam estados reconhecidos e referências JSON Pointer. Não executam "
        "instruções do arquivo, não reproduzem campos de credenciais e não autenticam "
        "assinaturas. Para confiança criptográfica, use o verificador existente do Guardian.",
        "",
    ]
    for name, component in data["components"].items():
        ctx = context(name)
        lines += [
            "## " + name,
            "",
            component["purpose"],
            "",
            component["validation"],
            "",
            "Contrato atual:",
            "",
            "```json",
            json.dumps(ctx["contract"], ensure_ascii=False, indent=2),
            "```",
            "",
            "| Arquivo | SHA-256 |",
            "|---|---|",
        ]
        lines += [f"| {f.get('implementation',f['path'])} | {f['sha256']} |" for f in ctx["files"]]
        lines += [""]
    lines += [
        "## Manutenção",
        "",
        "Ao alterar um componente, consulte impacto, leia os arquivos "
        "indicados, atualize contratos e vínculos quando necessário, execute os testes "
        "apropriados e regenere esta documentação. O CI rejeita documentação gerada "
        "desatualizada. Hashes detectam mudança de conteúdo, mas não provam que o catálogo "
        "de dependências continua completo.",
        "",
        "A medição compara bytes UTF-8 do contexto compacto, dos arquivos selecionados e "
        "dos arquivos Python rastreados no Git. Não mede tokens de um modelo nem custo "
        "real de uma tarefa. Não há comprovação de economia de tokens ou de taxa de "
        "acerto da IA neste piloto; isso exige tarefas equivalentes com modelo e tokenizer definidos.",
        "",
    ]
    return "\n".join(lines)


def measure():
    tracked = (
        subprocess.check_output(["git", "ls-files", "-z", "*.py"], cwd=ROOT)
        .decode()
        .split("\0")
    )
    baseline = sum(len((ROOT / p).read_bytes()) for p in tracked if p)
    rows = []
    for name in catalog()["components"]:
        ctx = context(name)
        compact = len(
            json.dumps(ctx, ensure_ascii=False, separators=(",", ":")).encode()
        )
        rows.append(
            dict(
                component=name,
                compact_utf8_bytes=compact,
                selected_files_utf8_bytes=sum(f["bytes"] for f in ctx["files"]),
                tracked_python_utf8_bytes=baseline,
            )
        )
    return dict(unit="UTF-8 bytes; not model tokens", components=rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    c = sub.add_parser("contexto")
    c.add_argument("component")
    c.add_argument("--source", action="store_true")
    i = sub.add_parser("impacto")
    i.add_argument("path")
    e = sub.add_parser("explicar")
    e.add_argument("file", type=Path)
    e.add_argument("--json", action="store_true")
    d = sub.add_parser("docs")
    d.add_argument("--check", action="store_true")
    sub.add_parser("medir")
    state = sub.add_parser('estado')
    state.add_argument('--refresh', action='store_true')
    state.add_argument('--summary', type=Path, action='append', default=[])
    metrics = sub.add_parser('economia')
    metrics.add_argument('--component', default='saas-cli')
    metrics.add_argument('--summary', type=Path, action='append', default=[])
    metrics.add_argument('--download-tokenizer', action='store_true')
    metrics.add_argument('--output', type=Path)
    args = parser.parse_args()
    try:
        if args.action == 'estado':
            from tools.dev_state import refresh, inspect
            result = refresh(args.summary) if args.refresh else inspect()
            print(json.dumps(result,ensure_ascii=False,separators=(',',':')));return
        if args.action == 'economia':
            from tools.context_metrics import measure as metrics_measure
            result = metrics_measure(args.component,args.summary,args.download_tokenizer)
            if args.output:
                args.output.parent.mkdir(parents=True,exist_ok=True)
                args.output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
            print(json.dumps(result,ensure_ascii=False,separators=(',',':')));return
        if args.action == "docs":
            body = docs()
            if args.check:
                if not GENERATED.exists() or GENERATED.read_text() != body:
                    raise ValueError("Generated documentation is stale; run docs")
                print("Documentação atualizada")
                return
            GENERATED.parent.mkdir(parents=True, exist_ok=True)
            GENERATED.write_text(body)
            return
        if args.action == "contexto":
            result = context(args.component, args.source)
        elif args.action == "impacto":
            result = impact(args.path)
        elif args.action == "medir":
            result = measure()
        else:
            if args.file.stat().st_size > 2_000_000:
                raise ValueError("Evidence too large")
            result = explain(json.loads(args.file.read_text()))
            if not args.json:
                print(result["notice"])
                for item in result["observations"]:
                    print(item["text"], "[" + item["pointer"] + "]")
                if result["status"] in ("inconsistent", "unsupported"):
                    raise SystemExit(2)
                return
        print(json.dumps(result, ensure_ascii=False, indent=2))
        if result.get("status") in ("inconsistent", "unsupported"):
            raise SystemExit(2)
    except (ValueError, KeyError, OSError, TypeError) as exc:
        parser.exit(
            2,
            f"Erro: {type(exc).__name__}. Confira entrada, componente e documentação.\n",
        )
