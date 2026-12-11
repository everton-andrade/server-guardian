"""Inventário e diagnóstico local de kernel para servidores Linux."""
import argparse
import json
from pathlib import Path

from modules.module_02.inventory import collect_inventory
from modules.module_03.adapters.inventory import parse_inventory
from modules.module_03.detectors.sysctl import read_value
from modules.module_03.planners.plan import create_plan
from modules.module_03.policies.catalog import CONTROLS


def audit():
    inventory = collect_inventory()
    values = {c.key: read_value(c.key, Path("/proc/sys")) for c in CONTROLS}
    return create_plan(parse_inventory(inventory), values)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="emitir relatório JSON")
    args = parser.parse_args()
    report = audit()
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return
    host = report["inventory"]
    print(f'{host["distribution"]} {host["version"]} | kernel {host["kernel"]}')
    print("Diagnóstico local de kernel · somente leitura")
    counts = report["summary"]
    ready = counts.get("pass", 0)
    review = counts.get("deviation", 0)
    other = len(report["controls"]) - ready - review
    print(f"{ready} conforme(s) · {review} para revisar · {other} sem conclusão aplicável")
    verdicts = {"pass": "conforme", "deviation": "revisar", "review_required": "revisão de aplicabilidade",
                "unsupported": "sistema sem suporte"}
    risks = {"low": "baixo", "medium": "médio", "high": "alto"}
    for item in report["controls"]:
        observed = item["observed"]
        value = observed["value"] if observed["value"] is not None else "indisponível"
        print(f'{item["key"]}: {value} | referência {item["desired"]}'
              f' | {verdicts.get(item["verdict"], "sem conclusão")} | risco do ajuste: {risks.get(item["risk"], item["risk"])}')

    print("Próximo passo: consulte docs/TESTE-UMA-MAQUINA.md para revisar um ajuste.")


if __name__ == "__main__":
    main()
