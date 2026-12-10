#!/usr/bin/env python3
"""Escolher blocos e reutilizar planos/execução dos controles existentes."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "tools"))
sys.path.insert(
    0, str(Path(__file__).resolve().parent / "sg-module00-controller-agent-v0.1")
)
from block_catalog import BlockCatalog, EFFECTS


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="saída para automação")
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("listar")
    for name in ["selecionar", "planejar"]:
        p = sub.add_parser(name)
        p.add_argument("--bloco", action="append", required=True)
        p.add_argument("--evitar", action="append", choices=sorted(EFFECTS), default=[])
        if name == "planejar":
            p.add_argument(
                "--controle",
                help="Escolha um passo quando o bloco contém vários controles",
            )
            p.add_argument("--grupo", type=Path, required=True)
            p.add_argument("--journal", type=Path, required=True)
            p.add_argument("--output", type=Path, required=True)
    p = sub.add_parser("executar")
    p.add_argument("plano", type=Path)
    p.add_argument("--grupo", type=Path, required=True)
    p.add_argument("--journal", type=Path, required=True)
    p.add_argument("--confirm", action="store_true")
    args = parser.parse_args()
    catalog = BlockCatalog()
    if args.action == "listar":
        result = dict(blocks=list(catalog.blocks.values()))
    elif args.action == "executar":
        from control_plans import run_plan

        result = run_plan(args.grupo, args.journal, args.plano, args.confirm)
    else:
        selected = catalog.select(args.bloco, args.evitar)
        result = selected.document()
        if args.action == "planejar":
            if not result["executable"]:
                raise ValueError(
                    "Experimental block or empty selection: execution unavailable"
                )
            ids = [c.id for c in selected.controls]
            cid = args.controle or (ids[0] if len(ids) == 1 else None)
            if cid not in ids:
                raise ValueError("Choose --controle from: " + ", ".join(ids))
            from control_plans import create_plan

            result = create_plan(args.grupo, args.journal, cid, args.output)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    elif args.action == "listar":
        for block in result["blocks"]:
            print(
                f"{block['id']} — {block['title']} [{block['status']}; {block['impact']}]"
            )
            print("  Efeitos: " + ", ".join(block["effects"]))
            print("  " + block["explanation"])
    elif args.action == "selecionar":
        print("Blocos: " + ", ".join(result["blocks"]))
        print("Efeitos: " + ", ".join(result["effects"]))
        for control in result["controls"]:
            print(control["id"] + " — " + control["declaration"]["description"])
        print("Passos únicos: " + str(len(result["controls"])))
        if result["blocked"]:
            print("Execução bloqueada: " + ", ".join(result["blocked"]))
        print("Cada passo conserva seu plano, aprovação e recuperação próprios.")
    elif args.action == "planejar":
        print("Plano salvo: " + str(args.output))
        print("Controle: " + result["control"]["control_id"])
        print("Hash: " + result["plan_hash"])
        print("Revise o plano antes de executar com --confirm.")
    else:
        print("Estado: " + str(result["status"]))
        for step in result.get("steps", []):
            print(step["target"] + ": " + step["status"])


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as exc:
        raise SystemExit(str(exc))
