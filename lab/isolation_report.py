"""Publish only reviewed QA evidence, using the existing signature verifiers."""

import argparse
import hashlib
import html
import json
from pathlib import Path
import shutil
import sqlite3
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [
    str(ROOT),
    str(ROOT / "tools"),
    str(ROOT / "sg-module00-controller-agent-v0.1"),
]
from control_catalog import Catalog
from control_broker import verify_receipt
from server_guardian_core.canonical import canonical_json
from server_guardian_core.models import ResponseEnvelope
from sg00.identity import read_public, verify
from sg00.evidence_chain import check
from lab.isolation_inventory import write as write_contracts

ADDITIONAL = {"fresh_adversarial", "fresh_supported_set_combination", "fresh_group"}


def walk(value):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from walk(child)
    elif isinstance(value, list):
        for child in value:
            yield from walk(child)


def scopes(runs):
    rows = []
    image = artifact = None
    seen = set()
    for root in runs:
        doc = json.loads((root / "summary.json").read_text())
        identity = (doc["image"]["digest"], doc["artifact_sha256"])
        if image is None:
            image, artifact = identity
        if identity != (image, artifact):
            raise ValueError("Mixed baseline or candidate artifact")
        for row in doc["scenarios"]:
            if row["status"] != "passed":
                raise ValueError("Unqualified scenario")
            scope = (
                row.get("control")
                if row["scenario"] == "fresh_independent"
                else row["scenario"]
            )
            if scope in seen:
                raise ValueError("Duplicate qualification scope: " + scope)
            seen.add(scope)
            rows.append((root, row))
    required = {c.id for c in Catalog().controls} | ADDITIONAL
    if seen != required:
        raise ValueError(
            "Incomplete qualification matrix: " + str(sorted(required - seen))
        )
    return rows, image, artifact


def case_paths(root, row):
    guest = json.loads((root / "summary.json").read_text()).get("distribution", {}).get("name", "noble")
    if row["scenario"] == "fresh_independent":
        return [(root / "cases" / row["control"], guest)]
    if row["scenario"] == "fresh_adversarial":
        return [(root / "cases/faults", guest)]
    if row["scenario"] == "fresh_supported_set_combination":
        return [(root / "cases/combined", guest)]
    if row["scenario"] == "fresh_group":
        return [
            (root / "cases/groups-pilot", "ubuntu"),
            (root / "cases/groups-peer", "noble"),
        ]
    raise ValueError("Unknown scenario")


def verify_documents(documents, pins, agents):
    seen = set()
    broker_count = agent_count = 0
    boots = set()
    for item in walk(documents):
        if "signature" not in item:
            continue
        fingerprint = hashlib.sha256(
            json.dumps(item, sort_keys=True).encode()
        ).hexdigest()
        if fingerprint in seen:
            continue
        seen.add(fingerprint)
        if str(item.get("schema", "")).startswith("sg.controls."):
            pin, controller = pins[
                item.get("server_id") or item["request"]["server_id"]
            ]
            result = verify_receipt(item, pin, controller)
            boot = item.get("boot_id") or result.get("boot_id")
            if boot:
                boots.add(boot)
            broker_count += 1
        elif "evidence_manifest_hash" in item and "request_id" in item:
            agent = agents[item["server_id"]]
            if not verify(
                canonical_json(
                    ResponseEnvelope.model_validate_json(json.dumps(item), strict=True),
                    omit_signature=True,
                ),
                item["signature"],
                agent,
            ):
                raise ValueError("Agent signature failed")
            check(
                item["result"]["evidence_manifest"],
                item["evidence_manifest_hash"],
                item["result"]["inventory"],
                item["request_id"],
                item["server_id"],
                agent,
            )
            agent_count += 1
    return broker_count, agent_count, boots


def verify_public(root):
    """Recheck exported signatures without access to any private state."""
    pins, agents = {}, {}
    for folder in (root / "cases").glob("*/*"):
        pin = json.loads((folder / "broker-pin.json").read_text())
        controller = read_public(folder / "controller-public.json", "controller")
        agent = read_public(folder / "agent-public.json", "agent")
        pins[pin["server_id"]] = (pin, controller)
        agents[agent["id"]] = agent
    documents = [json.loads(p.read_text()) for p in root.rglob("*.json")]
    broker, agent, boots = verify_documents(documents, pins, agents)
    expected = json.loads((root / "summary.json").read_text())["signatures"]
    if (broker, agent, sorted(boots)) != (
        expected["broker_receipts"],
        expected["agent_responses"],
        expected["broker_boot_ids"],
    ):
        raise ValueError("Exported signature counts differ from summary")
    return dict(status="passed", broker_receipts=broker, agent_responses=agent)


def export(runs, output, regression):
    qualified, image, artifact = scopes(runs)
    platforms = {json.loads((run / "summary.json").read_text()).get("distribution", {}).get("platform", "Ubuntu Server 24.04 amd64") for run in runs}
    if len(platforms) != 1:
        raise ValueError("Mixed platform qualification")
    platform_name = platforms.pop()
    if output.exists():
        raise FileExistsError(output)
    for run in runs:
        if list(run.rglob("disk.qcow2")):
            raise ValueError("Guest disk still present; finish/dispose scenario first")
    output.mkdir(parents=True)
    pins = {}
    agents = {}
    controllers = {}
    cases = []
    documents = []
    api_reports = []
    for run, row in qualified:
        for case, name in case_paths(run, row):
            private = case / "private" / name
            public = case / "reports" / name
            registry = json.loads((private / "targets.json").read_text())
            state = Path(registry["targets"][0]["controller_state"])
            controller = read_public(state / "identity.json", "controller")
            agent = read_public(private / "agent.json", "agent")
            pin = json.loads((private / "pin.json").read_text())
            if pin["server_id"] in pins or agent["id"] in agents:
                raise ValueError("Guest identity reused")
            pins[pin["server_id"]] = (pin, controller)
            agents[agent["id"]] = agent
            controllers[controller["id"]] = controller
            destination = output / "cases" / case.name / name
            shutil.copytree(public, destination)
            for filename, value in [
                ("controller-public.json", controller),
                ("agent-public.json", agent),
                ("broker-pin.json", pin),
            ]:
                (destination / filename).write_text(json.dumps(value, indent=2))
            audits = []
            with sqlite3.connect(
                "file:" + str(private / "operation/journal.sqlite") + "?mode=ro",
                uri=True,
            ) as db:
                audits = [
                    json.loads(r[0])
                    for r in db.execute(
                        "SELECT response FROM observations WHERE response IS NOT NULL"
                    )
                ]
            (destination / "signed-agent-audits.json").write_text(
                json.dumps(audits, indent=2)
            )
            cases.append(
                dict(
                    case=case.name,
                    node=name,
                    agent_id=agent["id"],
                    broker_id=pin["server_id"],
                    controller_id=controller["id"],
                )
            )
            case_boots = set()
            receipt_boots = set()
            for path in destination.rglob("*.json"):
                data = json.loads(path.read_text())
                documents.append(data)
                for receipt in walk(data):
                    if "signature" in receipt and str(
                        receipt.get("schema", "")
                    ).startswith("sg.controls."):
                        boot = receipt.get("boot_id") or receipt.get("result", {}).get(
                            "boot_id"
                        )
                        if boot:
                            receipt_boots.add(boot)
                if path.parent.name == "api":
                    if data["status"] != "passed" or len(data["checks"]) != 7:
                        raise ValueError("Application checks incomplete")
                    api_reports.append(data)
                    case_boots.add(data["boot_id"])
            expected_reboots = 3 if row["scenario"] == "fresh_independent" else 2
            observed_boots = case_boots | receipt_boots
            if len(observed_boots) - 1 != expected_reboots:
                raise ValueError("Boot evidence does not cover expected lifecycle")
            cases[-1]["api_boot_ids"] = sorted(case_boots)
            cases[-1]["observed_boot_ids"] = sorted(observed_boots)
            cases[-1]["verified_reboots"] = len(observed_boots) - 1
        operations = run / "reports"
        if operations.exists():
            dest = output / "workflow" / run.name
            if not dest.exists():
                shutil.copytree(operations, dest)
    for path in (
        (output / "workflow").rglob("*.json") if (output / "workflow").exists() else []
    ):
        documents.append(json.loads(path.read_text()))
    broker_count, agent_count, boots = verify_documents(documents, pins, agents)
    if broker_count < 5 or agent_count < len(cases):
        raise ValueError("Insufficient signed evidence")
    count = len(Catalog().controls)
    if len(cases) != count + 4 or len(controllers) != count + 3:
        raise ValueError("Unexpected fresh-identity matrix")
    unit = json.loads((regression / "summary.json").read_text())
    if unit["status"] != "passed":
        raise ValueError("Regression not passed")
    shutil.copy2(regression / "summary.json", output / "regression.json")
    shutil.copy2(regression / "junit.xml", output / "regression-junit.xml")
    write_contracts(output / "contracts")
    summary = dict(
        schema_version=1,
        status="passed",
        platform=platform_name,
        image_digest=image,
        image_digest_algorithm=json.loads((runs[0] / "summary.json").read_text())["image"]["algorithm"],
        **({"image_sha256": image} if len(image) == 64 else {}),
        tested_artifact_sha256=artifact,
        input_runs=[
            dict(
                name=run.name, provenance=json.loads((run / "summary.json").read_text())
            )
            for run in runs
        ],
        independent_controls=[
            row for _, row in qualified if row["scenario"] == "fresh_independent"
        ],
        additional_scenarios=[
            row for _, row in qualified if row["scenario"] != "fresh_independent"
        ],
        fresh_guests=cases,
        verified_reboots=sum(c["verified_reboots"] for c in cases),
        signatures=dict(
            broker_receipts=broker_count,
            agent_responses=agent_count,
            broker_boot_ids=sorted(boots),
        ),
        api_reports=len(api_reports),
        api_check_executions=sum(len(r["checks"]) for r in api_reports),
        regression=unit["counts"],
        experimental_controls="Contracts/refactor plan only; product execution blocked",
        production_eligibility_changed=False,
        trust="Official image HTTPS/published SHA256; GPG checksum signature not independently verified; per-case lab identities, not external certification",
    )
    (output / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2)
    )
    text = [
        "# Controles independentes — resultados",
        "",
        f"Os controles integrados foram testados separadamente em VMs novas derivadas da mesma imagem oficial: {platform_name}. Cada cenário tem disco gravável e identidades próprios.",
        "",
        "| Controle | Resultado | Reboots de verificação |",
        "|---|---|---|",
    ]
    for row in summary["independent_controls"]:
        text.append(
            "| " + row["control"] + " | Aprovado | " + str(row["reboots"]) + " |"
        )
    text += [
        "",
        f"Nos cenários aprovados foram usados {len(cases)} guests novos, {len(controllers)} identidades de Controller e Agents/brokers distintos por guest. O grupo compartilha um Controller entre seus dois Agents.",
        f"Verificação pública: {broker_count} recibos de broker e {agent_count} respostas do Agent com assinaturas verificadas pelas rotinas existentes. API/SQL: {len(api_reports)} relatórios, {summary['api_check_executions']} execuções dos sete cenários; não são cenários únicos diferentes.",
        "",
        "## Escopo e limites",
        "",
        "Os fixtures adversariais de sysctl são explícitos e restritos ao controle selecionado. Aplicação, repetição, persistência, recuperação e retorno ao estado nativo foram conferidos. Não atribuir ao sistema nativo um ganho de índice medido em fixture.",
        "Falhas, combinação do conjunto suportado e grupo com piloto/peer foram executados em cenários novos separados. O cenário de grupo usa SG-03-KPTR. O gate semântico de falha é sintético; a API real continuou saudável. Isso não prova todos os subconjuntos, toda aplicação de cliente ou desempenho em produção.",
        f"Esta matriz cobre {platform_name} e a aplicação de referência; não reexecuta homologação de DNSSEC/DoT, outras distribuições, hardware real ou outros hipervisores. Controller roda no host do laboratório; Agent/broker são instalados por cenário. Origem por HTTPS e hash publicado, sem validação GPG independente. Não é certificação externa.",
        "Os perfis experimentais de arquivos, permissões, serviços e pacotes NÃO foram promovidos ao broker: contratos, conflitos, dependências e plano incremental estão em contracts/CONTRATOS.md. Nenhuma autorização, criptografia, proteção contra replay, rollback ou teste de segurança existente foi removido.",
        "Apenas relatórios públicos e identidades públicas estão neste pacote. Chaves privadas, seeds, discos e bancos privados de controle não são exportados. O código executável de produto testado corresponde ao artifact_sha256 registrado; um ZIP final que acrescente apenas laboratório/documentação deve ter essa diferença declarada.",
        "",
        "## Regressão",
        "",
        str(unit["counts"]),
    ]
    (output / "RESULTADOS.md").write_text("\n".join(text) + "\n")
    write_html(output, summary, text)
    return summary


def write_html(output, summary, text):
    escape = html.escape
    controls = "".join(
        "<tr><td>"
        + escape(row["control"])
        + "</td><td>Aprovado</td><td>"
        + str(row["reboots"])
        + "</td><td>Outros controles preservados</td></tr>"
        for row in summary["independent_controls"]
    )
    body = "<h1>Controles independentes</h1><p>" + html.escape(summary["platform"]) + " · Aplicação, persistência e recuperação em VMs novas</p>"
    body += "<div class=cards>"
    for value, label in [
        (len(summary["independent_controls"]), "controles isolados aprovados"),
        (len(summary["fresh_guests"]), "VMs novas nos cenários aprovados"),
        (summary["verified_reboots"], "reinicializações observadas nas evidências"),
        (summary["api_check_executions"], "execuções de verificações HTTP/SQL"),
    ]:
        body += "<div><strong>" + str(value) + "</strong><br>" + label + "</div>"
    body += (
        "</div><h2>Resultados por controle</h2><table><thead><tr><th>Controle</th><th>Resultado</th><th>Reboots</th><th>Isolamento</th></tr></thead><tbody>"
        + controls
        + "</tbody></table>"
    )
    body += "<h2>Cenários adicionais aprovados</h2><ul><li>Falhas: crash após escrita, replay, assinatura adulterada, drift, declaração ausente, edição externa e recuperação sem chave do Controller.</li><li>Combinação: conjunto suportado aplicado, verificado após reboot e recuperado em ordem inversa.</li><li>Grupo (SG-03-KPTR): falha na piloto impede avanço do peer; sucesso libera cada máquina após verificar seu reboot; recuperação de ambas.</li></ul>"
    body += (
        "<h2>Evidências e regressão</h2><p>"
        + str(summary["signatures"]["broker_receipts"])
        + " recibos de broker e "
        + str(summary["signatures"]["agent_responses"])
        + " respostas do Agent com assinaturas verificadas. "
        + str(summary["api_reports"])
        + " relatórios repetem sete cenários reais HTTP/SQL.</p><p>Regressão: "
        + escape(str(summary["regression"]))
        + ". Testes locais e ensaios de VM têm escopos distintos.</p>"
    )
    body += "<h2>Escopo e limites</h2>"
    begin = text.index("## Escopo e limites") + 1
    end = text.index("## Regressão")
    body += "".join("<p>" + escape(line) + "</p>" for line in text[begin:end] if line)
    body += (
        '<h2>Arquivos de referência</h2><ul><li><a href="summary.json">Resultado para máquina (JSON)</a></li><li><a href="RESULTADOS.md">Relatório em texto</a></li><li><a href="contracts/CONTRATOS.md">Contratos, conflitos e bloqueios</a></li><li><a href="regression-junit.xml">Regressão em JUnit XML</a></li></ul><h2>Artefato efetivamente testado</h2><code>'
        + escape(summary["tested_artifact_sha256"])
        + "</code>"
    )
    (output / "relatorio.html").write_text(
        '<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Qualificação independente — Server Guardian</title><style>body{max-width:1050px;margin:24px auto;padding:20px;font:16px/1.6 system-ui;color:#182634;background:#f7f9fc}h1,h2{line-height:1.2}.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:12px}.cards div{background:#e2f1eb;padding:18px;border-radius:10px}.cards strong{font-size:32px}table{width:100%;border-collapse:collapse;background:white}td,th{padding:12px;text-align:left;border-bottom:1px solid #d8e0e8}code{overflow-wrap:anywhere}a{color:#1159a7}</style>'
        + body
        + "</html>"
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--verify-public", type=Path)
    p.add_argument("--run", type=Path, action="append")
    p.add_argument("--output", type=Path)
    p.add_argument("--regression", type=Path)
    args = p.parse_args()
    if args.verify_public:
        print(json.dumps(verify_public(args.verify_public)))
        return
    if not (args.run and args.output and args.regression):
        p.error("Export requires --run, --output and --regression")
    result = export(args.run, args.output, args.regression)
    print(
        json.dumps(
            dict(
                status=result["status"],
                guests=len(result["fresh_guests"]),
                api_reports=result["api_reports"],
                signatures=result["signatures"],
            )
        )
    )


if __name__ == "__main__":
    main()
