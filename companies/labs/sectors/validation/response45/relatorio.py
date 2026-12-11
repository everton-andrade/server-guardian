"""Constrói a matriz do exercício a partir das medições efetivamente guardadas."""

from companies.pentest.api import catalog as scenario_catalog

import argparse
import html
import json
import xml.etree.ElementTree as ET
from pathlib import Path

PHASES = ("antes", "ativo", "revertido")


def load(path):
    return json.loads(path.read_text())


def results(folder):
    xml = ET.parse(folder / "junit.xml")
    tests = {}
    for node in xml.iter("testcase"):
        key = (node.get("classname"), node.get("name").split("[")[0])
        tests.setdefault(key, []).append(
            all(node.find(tag) is None for tag in ("failure", "error", "skipped"))
        )
    return {
        "tests": tests,
        "fixtures": load(folder / "sondas.json")["resultados"],
        "response": load(folder / "exercicio.json"),
        "api": load(folder / "api.json"),
        "final": load(folder / "api-final.json"),
        "phase": load(folder / "fase.json"),
        "test_count": sum(len(matches) for matches in tests.values()),
    }


def observation(row, data):
    evidence = {}
    key = row["id"]
    for nodeid in row["testes"]:
        path, name = nodeid.split("::")
        matches = data["tests"].get((path[:-3].replace("/", "."), name))
        evidence[nodeid] = bool(matches and all(matches))
    if key in {str(i) for i in (1, 2, 3, 4, 5, 6, 7, 8, 13, 14, 15, 25, 26, 27, 32)}:
        evidence["estímulo local observado pelo Labs"] = (
            data["fixtures"].get(key, {}).get("status") == "observado"
        )
    if key.startswith("R"):
        evidence["modelo de resposta do Labs"] = (
            data["response"].get(key, {}).get("simulacao") is True
        )
    if key == "17":
        evidence["HTTP 401 e controle positivo"] = all(
            value.get("anonymous_status") == 401
            and value.get("checks", {}).get("authenticated_data") is True
            and value.get("checks", {}).get("anonymous_denied") is True
            for value in (data["api"], data["final"])
        )
    passed = bool(evidence) and all(evidence.values())
    effect = "estímulo de laboratório observado; bloqueio do sistema não medido"
    if key == "17":
        effect = "HTTP 401 no serviço da VM; leitura com token preservada"
    elif key in {"10", "11", "18", "19", "20", "21", "22", "23", "31", "35", "R4"}:
        effect = "recusa confirmada pelo contrato testado; consultar o alcance"
    elif key in {"13", "14"}:
        effect = "certificado recusado na validação TLS local"
    elif key in {"4", "24", "28", "R9"}:
        effect = "recuperação ou persistência avaliada; consultar o alcance"
    elif key.startswith("R"):
        effect = (
            "decisão avaliada no modelo; contrato do produto exercitado em separado"
        )
    detection = "detecção pelo Response não medida"
    if key in {"33", "36", "R1", "R2", "R9"}:
        detection = "observação do Response exercitada com transporte sintético; consultar o alcance"
    elif key in {"7", "9", "12", "16", "34", "35"}:
        detection = "diagnóstico, sensor ou verificador exercitado em isolamento"
    api_ok = all(
        v["rows"] == 100
        and v["checks"].get("health") is True
        and v["checks"].get("authenticated_data") is True
        for v in (data["api"], data["final"])
    )
    return {
        "resultado": (
            "medido" if evidence and all(evidence.values()) else "inconclusivo"
        ),
        "evidencias": evidence,
        "efeito": effect if passed else "inconclusivo",
        "deteccao": detection if passed else "inconclusivo",
        "api_da_fase_antes_e_depois_da_bateria": "íntegra" if api_ok else "revisar",
    }


def control_values(path, phase):
    values = {}
    for line in path.read_text().splitlines():
        name, label, value = line.split()
        if label != phase or name in values:
            raise ValueError(f"Recibo inesperado: {line}")
        values[name] = int(value)
    return values


def report(root, *, cli_only=False):
    catalog = scenario_catalog()
    data = {phase: results(root / phase) for phase in PHASES}
    rows = [
        {**row, "fases": {phase: observation(row, d) for phase, d in data.items()}}
        for row in catalog
    ]
    digest = data["antes"]["api"]["sha256"]
    persisted = control_values(root / "persistencia.log", "rebooted")
    restored = control_values(root / "restaurado.log", "restored")
    first_boot = load(root / "r9-antes.json")["boot"]

    def complete_api(v):
        keys = {
            "health",
            "anonymous_denied",
            "invalid_token_denied",
            "authenticated_data",
            "restored_data",
        }
        return set(v["checks"]) == keys and all(v["checks"].values())

    def complete_phase(d):
        required = {
            "api.json",
            "sondas.json",
            "exercicio.json",
            "componentes.log",
            "api-final.json",
        }
        steps = d["phase"]["etapas"]
        return set(steps) == required and all(s["exit"] == 0 for s in steps.values())

    audit = load(root / "assinaturas.json")
    controllers = load(root / "isolamento.json")
    checks = {
        "recibos_conferidos_pela_audit": audit["assinaturas_validas"] is True
        and {k: v["status"] for k, v in audit["controles"].items()} == restored
        and {k: v["rebooted"] for k, v in audit["controles"].items()} == persisted,
        "isolamento_de_controllers": controllers["controllers_distintos"] == 2
        and controllers["solicitacoes_cruzadas_recusadas"] == 4,
        "45_cenarios_unicos": len(rows) == 45
        and {r["id"] for r in rows}
        == ({str(i) for i in range(1, 37)} | {f"R{i}" for i in range(1, 10)}),
        "todas_as_medicoes": all(
            p["resultado"] == "medido" for r in rows for p in r["fases"].values()
        ),
        "tres_boots": len({d["phase"]["boot"] for d in data.values()}) == 3,
        "cinco_status_assinados_por_fase": len(persisted) == 5
        and persisted.keys() == restored.keys(),
        "caso_preservado": first_boot == data["antes"]["phase"]["boot"]
        and all(
            load(root / f"r9-{p}.json")["boot"] == data[p]["phase"]["boot"]
            and all(load(root / f"r9-{p}.json")["checks"].values())
            for p in ("ativo", "revertido")
        ),
        "api_estavel": all(
            v["rows"] == 100 and v["sha256"] == digest and complete_api(v)
            for d in data.values()
            for v in (d["api"], d["final"])
        ),
        "etapas_sem_erro": all(complete_phase(d) for d in data.values()),
    }
    if not cli_only:
        checks["sessao_grafica"] = load(root / "gui.json")["item_sintetico_identificado"] is True
    return dict(
        ambiente="Debian CLI" if cli_only else "Debian CLI e GUI",
        escopo="Laboratório. Medido indica execução do ensaio dentro do alcance descrito.",
        verificacoes=checks,
        remediacao_autonoma_do_produto_homologada=False,
        recibos_verificados=audit["recibos"],
        testes_por_fase={p: d["test_count"] for p, d in data.items()},
        valores_persistentes=persisted,
        valores_restaurados=restored,
        cenarios=rows,
    )


def write(root, *, cli_only=False):
    data = report(root, cli_only=cli_only)
    (root / "resultado.json").write_text(json.dumps(data, ensure_ascii=False, indent=2))
    parts = [
        "<!doctype html><html lang='pt-BR'><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>",
        "<title>Guardian | Ensaio Debian e Response</title><style>body{font:1rem/1.5 system-ui;max-width:65rem;margin:auto;padding:1rem}table{border-collapse:collapse}th,td{text-align:left;border-bottom:1px solid #aaa;padding:.4rem}section{margin:1em 0}small{color:#414141}</style>",
        "<h1>Servidor Debian e Guardian Response</h1><p>36 cenários defensivos e 9 exercícios de resposta. Cada linha informa a evidência disponível. “Medido” registra a execução do ensaio e inclui observações de limitações do produto.</p>",
        "<h2>Resultado do laboratório</h2><ul>",
    ]
    parts.append(f"<li>Ambiente — {html.escape(data['ambiente'])}</li>")
    for name, value in data["verificacoes"].items():
        parts.append(
            f"<li>{html.escape(name.replace('_',' '))} — {'confirmado' if value else 'revisar'}</li>"
        )
    parts.append("</ul>")
    if all(data["cenarios"][36]["fases"][p]["resultado"] == "medido" for p in PHASES):
        parts.append(
            "<p>O Response identificou o alerta de integridade. A nota de recuperação deixou o arquivo de teste alterado. A restauração autônoma, autorização de remediação, reconciliação e parada de grupo foram ensaiadas no simulador. A API de pedidos foi medida em separado.</p>"
        )
    family = None
    for row in data["cenarios"]:
        if row["familia"] != family:
            family = row["familia"]
            parts.append(f"<h2>{html.escape(family)}</h2>")
        phases = " · ".join(f"{p}: {v['resultado']}" for p, v in row["fases"].items())
        parts.append(
            f"<section><b>{row['id']}. {html.escape(row['cenario'])}</b><br>{html.escape(row['alcance'])}<br><small>{phases}</small></section>"
        )
    (root / "relatorio.html").write_text("".join(parts) + "</html>")
    return all(data["verificacoes"].values())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("diretorio", type=Path)
    parser.add_argument("--somente-cli", action="store_true", help="Avaliar somente o Debian CLI")
    args = parser.parse_args()
    raise SystemExit(not write(args.diretorio, cli_only=args.somente_cli))
