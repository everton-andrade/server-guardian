"""Versioned offline maintenance reports."""

import json
import tempfile
from datetime import datetime, timezone
from html import escape
from pathlib import Path
from uuid import uuid4, uuid5, NAMESPACE_URL

BATCH_LABEL = {
    "pending_reboot": "Aguardando reinicialização",
    "pending_recovery_reboot": "Recuperação aguardando reinicialização",
    "verified_after_reboot": "Verificado após reinicialização",
    "verifying": "Conferindo",
    "service_failed_no_change": "Falha de serviço sem mudança",
    "queued": "Na fila",
    "applying": "Aplicando",
    "verified": "Verificado",
    "recovering": "Restaurando",
    "restored": "Restaurado",
    "precheck_failed": "Falha antes da mudança",
    "manual_intervention": "Intervenção necessária",
    "completed": "Concluído",
    "paused": "Pausado",
    "running": "Em execução",
    "pending_reconciliation": "Aguardando conferência",
    "low": "Baixo",
    "medium": "Médio",
    "high": "Alto",
    "critical": "Crítico",
}

LABEL = {
    "packages": "Pacotes",
    "ports": "Portas",
    "services": "Serviços",
    "kernel": "Kernel",
    "before": "Antes",
    "after": "Depois",
    "routine": "Rotina",
    "passed": "Aprovado",
    "failed": "Falhou",
    "no_result": "Sem resultado",
}


def persistence_label(persistence, scope):
    if scope == "runtime":
        return "Runtime"
    if not persistence:
        return "Ainda não verificada"
    if persistence.get("reboot_required"):
        return "Recuperação aguardando reboot"
    if persistence.get("restoration_verified_after_reboot"):
        return "Recuperação conferida após reboot"
    if persistence.get("verified_after_reboot"):
        return "Persistência conferida após reboot"
    if persistence.get("configuration_restored"):
        return "Arquivo restaurado"
    if persistence.get("file_matches"):
        return "Arquivo instalado; reboot não conferido"
    return "Arquivo divergente ou ausente"


def document(group, machines, rounds, recoveries, check_names=(), group_id=None):
    for batch in rounds:
        names = set()
        for check in batch["checks"]:
            names.add(check["name"])
            check["status"] = {True: "passed", False: "failed"}.get(
                check.get("passed"), "no_result"
            )
        for name in sorted(set(check_names) - names):
            batch["checks"].append(dict(name=name, passed=None, status="no_result"))
    return dict(
        schema_version=1,
        report_id=str(uuid4()),
        generated_at=datetime.now(timezone.utc).isoformat(),
        group_id=group_id
        or str(uuid5(NAMESPACE_URL, "server-guardian/group/" + group)),
        group=group,
        machines=machines,
        rounds=rounds,
        recoveries=recoveries,
    )


def timestamp(value):
    if not value:
        return "Sem coleta verificada"
    return (
        datetime.fromisoformat(value.replace("Z", "+00:00"))
        .astimezone(timezone.utc)
        .strftime("%d/%m/%Y %H:%M:%S UTC")
    )


def observations(event):
    if event.get("status") != "success":
        return "Coleta sem confirmação"
    changes = event.get("changes")
    if changes is None:
        return "Primeira coleta de referência"
    parts = []
    for key, diff in changes.items():
        title = LABEL.get(key, key)
        if "added" in diff:
            for field, label in (("removed", "saiu"), ("added", "entrou")):
                if diff.get(field):
                    parts.append(f"{title} · {label} " + ", ".join(diff[field]))
        elif key in ("ports", "services", "packages"):
            parts.append(f"{title} · comparação por hash ou mudança de cobertura")
        else:
            parts.append(f"{title} · {diff.get('before')} → {diff.get('after')}")
    for key, mode in event.get("coverage", {}).items():
        if mode in ("unavailable", "digest"):
            parts.append(
                LABEL.get(key, key)
                + (
                    " · indisponível"
                    if mode == "unavailable"
                    else " · cobertura por hash"
                )
            )
    return "\n".join(parts) or "Sem mudanças detectadas nos dados coletados"


def table(headers, rows, empty):
    def cells(tag, values):
        return "".join(f"<{tag}>{escape(str(v))}</{tag}>" for v in values)

    if not rows:
        return "<p>" + escape(empty) + "</p>"
    body = "".join("<tr>" + cells("td", row) + "</tr>" for row in rows)
    return (
        "<div class=scroll><table><thead><tr>"
        + cells("th", headers)
        + "</tr></thead><tbody>"
        + body
        + "</tbody></table></div>"
    )


def render(doc):
    machines = doc["machines"]
    current = sum(m["status"] == "current" for m in machines)
    latest = doc["rounds"][-1]["checks"] if doc["rounds"] else []
    passed = sum(c["status"] == "passed" for c in latest)
    html = [
        """<!doctype html><html lang="pt-BR"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Relatório de manutenção</title>
<style>*{box-sizing:border-box}body{font:16px/1.5 system-ui,sans-serif;color:#19333b;margin:0;background:#f2f6f5}main{max-width:72rem;margin:auto;padding:clamp(1rem,4vw,3rem);background:white}header{border-top:5px solid #126859}h1{font-size:2.3rem;margin:.6rem 0}h2{margin:2rem 0 .65rem}small{overflow-wrap:anywhere}.scroll{overflow:auto}table{border-collapse:collapse;width:100%}th,td{text-align:left;vertical-align:top;padding:.65rem;border-bottom:1px solid #cad7d4;white-space:pre-line;overflow-wrap:anywhere}th{background:#e7efed}footer{margin-top:2rem}@media print{main{max-width:none;padding:0}.scroll{overflow:visible}tr{break-inside:avoid}h2,h3{break-after:avoid}body{font-size:10pt}}</style><main><header><p>Server Guardian</p><h1>Relatório de manutenção</h1>""",
        f"<p>Grupo <strong>{escape(doc['group'])}</strong> · {timestamp(doc['generated_at'])}</p></header>",
        f"<p><b>{current}</b> em dia · <b>{len(machines)-current}</b> pendentes · Verificações aprovadas na última rodada: {passed} de {len(latest)}</p>",
    ]
    rows = []
    history = []
    for m in machines:
        events = m["history"]
        rows.append(
            (
                m["name"],
                "Em dia" if m["status"] == "current" else "Pendente",
                observations(events[-1]) if events else "Aguardando primeira coleta",
                timestamp(m["last_verified_audit"]),
            )
        )
        history.extend(
            (m["name"], timestamp(e["time"]), observations(e)) for e in reversed(events)
        )
    html += [
        "<h2>Estado das máquinas</h2>",
        table(
            ["Máquina", "Situação", "Última observação", "Última auditoria verificada"],
            rows,
            "Grupo vazio.",
        ),
    ]
    checks = [
        (
            timestamp(b["time"]),
            LABEL.get(b["phase"], b["phase"]),
            c["name"],
            LABEL[c["status"]],
        )
        for b in reversed(doc["rounds"])
        for c in b["checks"]
    ]
    html += [
        "<h2>Verificações de serviço</h2>",
        table(
            ["Rodada", "Etapa", "Serviço", "Resultado"],
            checks,
            "Sem verificações registradas.",
        ),
        "<h2>Histórico por máquina</h2>",
        table(["Máquina", "Data", "Observação"], history, "Sem coletas."),
        "<h2>Recuperações</h2>",
        table(
            ["Máquina", "Transação", "Valor restaurado"],
            [
                (r["machine"], r["transaction"], r["result"]["value_after"])
                for r in doc["recoveries"]
            ],
            "Nenhum recibo de rollback incluído.",
        ),
        f"<footer><small>Identificador do relatório · {escape(doc['report_id'])}</small></footer></main></html>",
    ]
    runs = doc.get("hardening_runs", [])
    rows, health_rows = [], []
    for run in runs:
        for step in run["steps"]:
            detail = step["detail"]
            before = (
                detail.get("receipt", {}).get("result", {}).get("value_before", "—")
            )
            applied = (
                detail.get("receipt", {}).get("result", {}).get("value_after", "—")
            )
            if detail.get("already_compliant"):
                applied = str(applied) + " (já conforme)"
            restored = (
                detail.get("rollback", detail.get("reconciliation", {}))
                .get("result", {})
                .get("value_after", "—")
            )
            persistence = (
                detail.get("reconciliation", detail.get("receipt", {}))
                .get("result", {})
                .get("persistence")
            )
            persistent_state = persistence_label(
                persistence, run["plan"]["control"].get("scope", "runtime")
            )
            rows.append(
                (
                    run["plan"]["control"]["control_id"],
                    run["plan"]["control"]["version"],
                    step["target"],
                    BATCH_LABEL.get(step["status"], step["status"]),
                    before,
                    applied,
                    restored,
                    detail.get("reason", "—"),
                    persistent_state,
                )
            )
            for phase in ("before", "after", "after_rollback", "after_reboot"):
                for check in detail.get(phase, []):
                    health_rows.append(
                        (
                            step["target"],
                            {
                                "before": "Antes",
                                "after": "Depois",
                                "after_rollback": "Após rollback",
                                "after_reboot": "Após reboot",
                            }[phase],
                            check["name"],
                            "Aprovado" if check["passed"] else "Falhou",
                        )
                    )
    if runs:
        html[-1] = (
            "<h2>Hardening e recuperação por lote</h2>"
            + table(
                [
                    "Controle",
                    "Versão",
                    "Máquina",
                    "Resultado",
                    "Antes",
                    "Aplicado",
                    "Restaurado",
                    "Motivo",
                    "Persistência",
                ],
                rows,
                "Nenhum lote registrado.",
            )
            + "<h2>Verificações das aplicações por mudança</h2>"
            + table(
                ["Máquina", "Etapa", "Verificação", "Resultado"],
                health_rows,
                "Sem verificações.",
            )
            + html[-1]
        )
    return "".join(html)


def export(doc, destination):
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        raise FileExistsError(f"Escolha uma nova pasta para o relatório: {destination}")
    with tempfile.TemporaryDirectory(dir=destination.parent) as temp:
        stage = Path(temp) / "report"
        stage.mkdir(mode=0o700)
        (stage / "manutencao.json").write_text(
            json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        (stage / "manutencao.html").write_text(render(doc), encoding="utf-8")
        stage.rename(destination)
