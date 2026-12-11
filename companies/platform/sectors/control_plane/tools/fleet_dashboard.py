"""Local Controller dashboard. Access remotely with an SSH tunnel."""

import argparse
import json
import re
from uuid import uuid4
from html import escape
from http.cookies import SimpleCookie
from controller_auth import Auth
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock, Thread
from urllib.parse import parse_qs, urlsplit

from fleet_report import BATCH_LABEL, observations, render, table, timestamp
from fleet_service import fleet_document
from client_views import (
    blocks_view,
    impact_review,
    enrollment_view,
    connection_profiles,
)

STYLE = """*{box-sizing:border-box}body{margin:0;background:#eef3f4;color:#19333b;font:16px/1.5 'Source Sans 3',system-ui,sans-serif}header{background:#163a40;color:white;padding:1rem 5vw}main{max-width:72rem;margin:2rem auto;padding:0 1rem}article{background:white;border:1px solid #d1deda;border-radius:8px;padding:1.4rem;margin:1rem 0}h1,h2{line-height:1.2}nav,form{display:inline}a{color:#086557}button{background:#155c52;color:white;border:0;border-radius:4px;padding:.55rem .8rem;margin:.25rem;cursor:pointer}td,th{text-align:left;padding:.5rem;border-bottom:1px solid #dae2e3}table{border-collapse:collapse;width:100%}.scroll{overflow:auto}summary{cursor:pointer;margin:.8rem 0}small{color:#43565a}input,select{font:inherit;max-width:100%;padding:.5rem;border:1px solid #8ba5a0;border-radius:4px}button{min-height:44px}nav a{display:inline-block;padding:.5rem}section.notice{border-left:4px solid #155c52;padding:1rem;background:#edf6f0}@media(max-width:600px){main{margin:1rem auto}article{padding:1rem}form{display:block}button{width:100%;margin:.5rem 0}}"""


def panel(docs, token, messages, role="operator", profiles=None):
    out = [
        '<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Frota · Server Guardian</title>',
        f'<style>{STYLE}</style><header>Server Guardian · Controller</header><main><h1>Frota</h1><p>Confira a última coleta das máquinas e revise as pendências do grupo.</p><a href="/">Atualizar estado</a> · <a href="/feedback">Conte sua experiência</a> · <a href="/security">Eventos e alertas</a>',
    ]
    out.append(
        f'<form method="post" action="/logout"><input type="hidden" name="token" value="{token}"><button>Sair</button></form>'
    )
    labels = {
        "running": "Em execução",
        "planned": "Na fila",
        "failed": "Falhou",
        "pending_reconciliation": "A confirmar",
    }
    total = sum(len(d["machines"]) for d in docs)
    pending = sum(m["status"] == "pending" for d in docs for m in d["machines"])
    guidance = ("Cadastre a primeira máquina para iniciar a auditoria." if not total else
                "Abra o grupo com pendências e verifique as máquinas indicadas." if pending else
                "Consulte o relatório mais recente e confira a data da coleta.")
    out.append(
        f'<section id="visao-geral"><h2>Visão geral</h2><p>{total} máquinas em {len(docs)} grupos · {pending} precisam de atenção</p><p>{guidance}</p><nav><a href="#grupos">Máquinas e grupos</a> · <a href="#melhorias-0">Melhorias</a> · <a href="#historico">Histórico e relatórios</a></nav></section><section id="grupos">'
    )
    for i, doc in enumerate(docs):
        machines = doc["machines"]
        out.append(
            f'<article><h2>{escape(doc["group"])}</h2><p>{len(machines)} máquinas · {sum(m["status"]=="pending" for m in machines)} pendentes</p>'
        )
        last = doc["rounds"][-1] if doc["rounds"] else {}
        checks = last.get("checks", [])
        if checks:
            approved = sum(check.get("passed") is True for check in checks)
            out.append(f'<p>Aplicações na última rodada · {approved} de {len(checks)} verificações aprovadas'
                       f' · {escape(timestamp(last.get("time")))}</p>')
            for check in checks:
                if check.get("passed") is not True:
                    state = "falhou" if check.get("passed") is False else "sem resultado"
                    out.append(f'<p>{escape(check["name"])} · {state}</p>')
        else:
            out.append('<p>Disponibilidade das aplicações sem medição nesta rodada.</p>')
        if messages.get(i):
            out.append(f'<p role="status">{escape(messages[i])}</p>')
        for action, title in [
            ("collect", "Auditar grupo"),
            ("before", "Coletar antes"),
            ("after", "Coletar depois"),
            ("retry", "Auditar pendentes"),
            ("sample", "Auditar amostra"),
        ]:
            if role != "operator":
                continue
            out.append(
                f'<form method="post" action="/{i}/{action}"><input type="hidden" name="token" value="{token}"><button>{title}</button></form>'
            )
        catalog = doc.get("catalog", [])
        out.append("<details><summary>Detalhes técnicos dos controles</summary>")
        out.append(
            table(
                [
                    "Controle",
                    "Versão",
                    "Risco",
                    "Edições",
                    "Sistemas declarados",
                    "Valor desejado",
                ],
                [
                    (
                        c["description"],
                        c["version"],
                        BATCH_LABEL.get(c["risk"], c["risk"]),
                        ", ".join(
                            "Gratuita" if e == "free" else "Paga" for e in c["editions"]
                        ),
                        " · ".join(
                            os + " " + ", ".join(versions)
                            for os, versions in c["supported_versions"].items()
                        ),
                        str(c["desired"]),
                    )
                    for c in catalog
                ],
                "",
            )
        )
        out.append("</details>")
        out.append(blocks_view(i, token, catalog, role == "operator"))
        out.append(enrollment_view(i, token, profiles or {}, role == "operator"))
        for run in doc.get("hardening_runs", []):
            out.append(
                table(
                    ["Lote", "Situação", "Piloto"],
                    [
                        (
                            run["id"],
                            BATCH_LABEL.get(run["status"], run["status"]),
                            run["plan"]["pilot"],
                        )
                    ],
                    "",
                )
            )
            if role == "operator":
                out.append(
                    f'<form method="post" action="/{i}/reconcile"><input type="hidden" name="token" value="{token}"><input type="hidden" name="batch" value="{run["id"]}"><button>Conferir recuperação local</button></form>'
                )
        for m in machines:
            history = m["history"]
            last = history[-1] if history else {}
            status = labels.get(
                last.get("status"), "Em dia" if m["status"] == "current" else "Pendente"
            )
            out.append(
                f'<details><summary><b>{escape(m["name"])}</b> · {status}</summary>'
            )
            out.append(
                table(
                    ["Última auditoria", "Agent", "Observação"],
                    [
                        (
                            timestamp(m["last_verified_audit"]),
                            m["agent_version"] or "Desconhecido",
                            observations(last),
                        )
                    ],
                    "",
                )
            )
            out.append("</details>")
        phases = {b["phase"]: b for b in doc["rounds"]}

        def checks(phase):
            return {
                c["name"]: c["status"] for c in phases.get(phase, {}).get("checks", [])
            }

        before, after = checks("before"), checks("after")
        names = sorted(
            before.keys() | after.keys(), key=lambda n: (after.get(n) != "failed", n)
        )
        state = {"passed": "Aprovado", "failed": "Falhou", "no_result": "Sem resultado"}
        out.append(
            table(
                ["Verificação", "Último antes", "Último depois"],
                [
                    (
                        n,
                        state.get(before.get(n), "Sem resultado"),
                        state.get(after.get(n), "Sem resultado"),
                    )
                    for n in names
                ],
                "Sem comparações registradas.",
            )
        )
        out.append(
            f'<p><a href="/{i}/html">Relatório HTML</a> · <a href="/{i}/json">Baixar JSON</a></p></article>'
        )
    return (
        "".join(out)
        + '</section><section id="historico"><h2>Histórico e relatórios</h2><p>Consulte os lotes e relatórios de cada grupo acima. JSON está disponível para integração; o relatório HTML é indicado para leitura.</p></section></main></html>'
    )


def make_server(groups, journal, port, auth):
    locks = [Lock() for _ in groups]
    messages = {}
    plans = {}
    from pilot_feedback import Feedback

    feedback = Feedback(auth)
    plan_dir = Path(journal).parent / "plans"
    profile_dir = Path(journal).parent / "connections"

    def execute(i, action, actor, fields=None):
        try:
            if action == "enroll":
                from fleet_enroll import enroll_entry

                entry = dict(
                    connection_profiles(profile_dir)[fields["profile"]],
                    name=fields["name"],
                )
                enroll_entry(groups[i], entry)
                messages[i] = (
                    "Máquina cadastrada. Conexão e auditoria assinada confirmadas."
                )
                auth.event(actor, action, str(groups[i]), "success")
                return
            if action in ("plan", "approve", "reconcile"):
                from control_plans import create_plan, run_plan, reconcile

                if action == "plan":
                    path = plan_dir / (str(uuid4()) + ".json")
                    plan = create_plan(groups[i], journal, fields["control"], path)
                    final = plan_dir / (plan["plan_hash"] + ".json")
                    path.rename(final)
                    plans[i] = plan["plan_hash"]
                    messages[i] = (
                        "Plano preparado. Abra o plano para revisar e aprovar."
                    )
                    auth.event(actor, action, str(groups[i]), plan["plan_hash"])
                    return
                if action == "approve":
                    path = plan_dir / (fields["plan_hash"] + ".json")
                    result = run_plan(groups[i], journal, path, True, actor)
                else:
                    result = reconcile(groups[i], journal, fields["batch"])
                messages[i] = "Lote " + BATCH_LABEL.get(
                    result["status"], result["status"]
                )
                auth.event(actor, action, result["id"], result["status"])
                return
            phase = action if action in ("before", "after") else "routine"
            _, ok = fleet_document(
                groups[i],
                journal,
                action if action in ("retry", "sample") else "collect",
                phase,
            )
            auth.event(actor, action, str(groups[i]), "success" if ok else "pending")
            messages[i] = (
                "Auditoria concluída." if ok else "Auditoria concluída com pendências."
            )
        except Exception as error:
            auth.event(actor, action, str(groups[i]), "failed")
            reason = (
                str(error)
                if isinstance(error, (ValueError, OSError))
                else type(error).__name__
            )
            messages[i] = (
                "Operação interrompida. Confira o cadastro e o journal. " + reason[:300]
            )
        finally:
            locks[i].release()

    class Handler(BaseHTTPRequestHandler):
        def end_headers(self):
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "same-origin")
            super().end_headers()

        def identity(self):
            cookie = SimpleCookie()
            try:
                cookie.load(self.headers.get("Cookie", ""))
                token = cookie["sg_session"].value if "sg_session" in cookie else ""
            except Exception:
                token = ""
            return token, auth.session(token)

        def redirect(self, location, cookie=None):
            self.send_response(303)
            self.send_header("Location", location)
            if cookie:
                self.send_header("Set-Cookie", cookie)
            self.end_headers()

        def login_form(self, denied=False):
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("X-Frame-Options", "DENY")
            self.end_headers()
            message = (
                "<p>Credenciais inválidas ou acesso temporariamente bloqueado.</p>"
                if denied
                else ""
            )
            self.wfile.write(
                (
                    f'<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Entrar · Server Guardian</title><style>{STYLE}</style><header>Server Guardian</header><main><article><h1>Entrar no Controller</h1>{message}<form method="post" action="/login"><p><label>Usuário <input name="username" autocomplete="username" required maxlength="64"></label></p><p><label>Senha <input name="password" type="password" autocomplete="current-password" required maxlength="1024"></label></p><button>Entrar</button></form></article></main></html>'
                ).encode()
            )

        def valid_host(self):
            return self.headers.get("Host", "").split(":")[0] in (
                "localhost",
                "127.0.0.1",
            )

        def do_GET(self):
            if not self.valid_host():
                return self.send_error(403)
            route = urlsplit(self.path).path.strip("/")
            _, user = self.identity()
            if route == "login":
                return self.login_form()
            if user is None:
                return self.redirect("/login")
            try:
                mime = "text/html"
                if route in ("security", "security/export"):
                    from security_events import EventStore, render as event_page
                    doc = EventStore(Path(journal).parent / 'security-events.sqlite').document()
                    if route.endswith('/export'):
                        mime = 'application/json'
                        data = json.dumps(doc, ensure_ascii=False, indent=2)
                    else:
                        data = event_page(doc, user['csrf'], user['role'] == 'operator', STYLE)
                elif route in ("feedback", "feedback/export"):
                    if route == "feedback/export":
                        if user["role"] != "operator":
                            return self.send_error(403)
                        mime = "application/json"
                        data = json.dumps(
                            feedback.export(), ensure_ascii=False, indent=2
                        )
                    else:
                        from pilot_feedback import render as feedback_page

                        data = feedback_page(
                            user["csrf"],
                            STYLE,
                            user["role"] == "operator",
                            feedback,
                            urlsplit(self.path).query == "salvo=1",
                        )
                elif not route:
                    data = panel(
                        [fleet_document(g, journal)[0] for g in groups],
                        user["csrf"],
                        messages,
                        user["role"],
                        connection_profiles(profile_dir),
                    )
                    links = "".join(
                        f'<p><a href="/{i}/plan/{sha}">Revisar plano do grupo {escape(str(i+1))}</a></p>'
                        for i, sha in plans.items()
                    )
                    data = data.replace("</main>", links + "</main>")
                else:
                    index, fmt = route.split("/", 1)
                    if (
                        not index.isdecimal()
                        or int(index) >= len(groups)
                        or (fmt not in ("html", "json") and not fmt.startswith("plan/"))
                    ):
                        return self.send_error(404)
                    doc = fleet_document(groups[int(index)], journal)[0]
                    if fmt.startswith("plan/"):
                        sha = fmt.removeprefix("plan/")
                        if not re.fullmatch("[0-9a-f]{64}", sha):
                            return self.send_error(404)
                        plan = json.loads((plan_dir / (sha + ".json")).read_text())
                        if plan["group_id"] != doc["group_id"]:
                            return self.send_error(403)
                        data = f'<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Aprovar plano</title><style>{STYLE}</style><main><h1>Plano de hardening</h1><p>{escape(plan["control"]["description"])} · {escape(plan["control"]["risk"])}</p><p>Piloto {escape(plan["pilot"])}</p><p>{escape(plan["control"]["rationale"])}</p>'
                        data += impact_review(plan["control"]["control_id"])
                        data += table(
                            ["Máquina", "Valor observado", "Valor desejado"],
                            [
                                (
                                    t["name"],
                                    t["initial"]["result"]["value_after"],
                                    plan["control"]["desired"],
                                )
                                for t in plan["targets"]
                            ],
                            "",
                        )
                        if plan["control"]["scope"] == "persistent":
                            data += "<p>O lote avança uma VM por vez. Reinicie a VM indicada e reconcilie antes de liberar a próxima.</p>"
                            conflicts = [
                                (
                                    t["name"],
                                    c.get("file", "—"),
                                    c.get("line", "—"),
                                    c.get("value", "—"),
                                    (
                                        "Bloqueia aplicação"
                                        if c.get("blocking")
                                        else "Anterior ao arquivo gerenciado"
                                    ),
                                )
                                for t in plan["targets"]
                                for c in t["initial"]["result"]
                                .get("persistence", {})
                                .get("conflicts", [])
                            ]
                            data += table(
                                [
                                    "Máquina",
                                    "Configuração",
                                    "Linha",
                                    "Valor",
                                    "Prioridade",
                                ],
                                conflicts,
                                "Sem divergências detectadas na inspeção.",
                            )

                        if user["role"] == "operator":
                            data += f'<form method="post" action="/{index}/approve"><input type="hidden" name="token" value="{user["csrf"]}"><input type="hidden" name="plan_hash" value="{sha}"><button>Aprovar lote com piloto</button></form>'
                        data += "</main></html>"
                    else:
                        data = (
                            render(doc)
                            if fmt == "html"
                            else json.dumps(doc, ensure_ascii=False, indent=2)
                        )
                    if fmt == "json":
                        mime = "application/json"
                self.send_response(200)
                self.send_header("Content-Type", mime + "; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Frame-Options", "DENY")
                if mime == "application/json":
                    self.send_header(
                        "Content-Disposition",
                        (
                            'attachment; filename="feedback-piloto.json"'
                            if route == "feedback/export"
                            else 'attachment; filename="manutencao.json"'
                        ),
                    )
                self.end_headers()
                self.wfile.write(data.encode())
            except (ValueError, IndexError, KeyError, OSError):
                self.send_error(400)

        def do_POST(self):
            if not self.valid_host():
                return self.send_error(403)
            origin = self.headers.get("Origin")
            if origin and origin != "http://" + self.headers.get("Host", ""):
                return self.send_error(403)
            length = self.headers.get("Content-Length", "")
            if not length.isdecimal() or int(length) > (
                16384 if self.path == "/feedback" else 4096
            ):
                return self.send_error(400)
            form = parse_qs(
                self.rfile.read(int(length)).decode("utf-8", errors="replace")
            )
            if self.path == "/login":
                name = form.get("username", [""])[0]
                password = form.get("password", [""])[0]
                if len(name) > 64 or len(password) > 1024:
                    return self.send_error(400)
                token = auth.login(name, password)
                if token is None:
                    return self.login_form(denied=True)
                return self.redirect(
                    "/", "sg_session=" + token + "; HttpOnly; SameSite=Strict; Path=/"
                )
            token, user = self.identity()
            if user is None:
                return self.send_error(401)
            if form.get("token") != [user["csrf"]]:
                return self.send_error(403)
            if self.path == '/security/ack':
                if user['role'] != 'operator':
                    auth.event(user['name'], 'acknowledge', '', 'denied')
                    return self.send_error(403)
                alert_id = form.get('id', [''])[0]
                if len(form.get('id', [])) != 1 or not re.fullmatch('[0-9a-f]{64}', alert_id):
                    return self.send_error(400)
                from security_events import EventStore
                changed = EventStore(Path(journal).parent / 'security-events.sqlite').acknowledge(alert_id, user['name'])
                auth.event(user['name'], 'acknowledge', alert_id, 'success' if changed else 'unchanged')
                return self.redirect('/security')
            if self.path == "/feedback":
                try:
                    if any(len(values) != 1 for values in form.values()):
                        raise ValueError("Campo repetido")
                    feedback.submit(
                        {
                            key: values[0]
                            for key, values in form.items()
                            if key != "token"
                        }
                        | {
                            key: ""
                            for key in ("confusing", "useful", "next")
                            if key not in form
                        }
                    )
                except ValueError:
                    return self.send_error(
                        400, "Revise os campos e confirme o armazenamento local"
                    )
                return self.redirect("/feedback?salvo=1")
            if self.path == "/logout":
                auth.logout(token)
                auth.event(user["name"], "logout", "", "success")
                return self.redirect(
                    "/login",
                    "sg_session=; Max-Age=0; HttpOnly; SameSite=Strict; Path=/",
                )
            parts = self.path.strip("/").split("/")
            if (
                len(parts) != 2
                or not parts[0].isdecimal()
                or parts[1]
                not in (
                    "retry",
                    "collect",
                    "before",
                    "after",
                    "sample",
                    "plan",
                    "approve",
                    "reconcile",
                    "enroll",
                )
            ):
                return self.send_error(404)
            i = int(parts[0])
            if i >= len(groups):
                return self.send_error(404)
            if user["role"] != "operator":
                auth.event(user["name"], parts[1], str(groups[i]), "denied")
                return self.send_error(403)
            fields = {}
            if parts[1] == "plan":
                from control_catalog import Catalog

                fields["control"] = form.get("control", [""])[0]
                try:
                    Catalog().lookup(fields["control"])
                    block = form.get("block", [""])[0]
                    if block:
                        from block_catalog import BlockCatalog

                        selection = BlockCatalog().select([block])
                        if selection.blocked or fields["control"] not in [
                            c.id for c in selection.controls
                        ]:
                            raise ValueError("Controle indisponível para esse bloco")
                except ValueError:
                    return self.send_error(400)
            if parts[1] == "enroll":
                fields["profile"] = form.get("profile", [""])[0]
                fields["name"] = form.get("name", [""])[0]
                if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", fields["name"]):
                    return self.send_error(400)
                try:
                    if fields["profile"] not in connection_profiles(profile_dir):
                        return self.send_error(400)
                except (ValueError, OSError):
                    return self.send_error(400)
            if parts[1] == "approve":
                fields["plan_hash"] = form.get("plan_hash", [""])[0]
                if not re.fullmatch("[0-9a-f]{64}", fields["plan_hash"]):
                    return self.send_error(400)
            if parts[1] == "reconcile":
                from uuid import UUID

                try:
                    fields["batch"] = str(UUID(form.get("batch", [""])[0]))
                except ValueError:
                    return self.send_error(400)
            if not locks[i].acquire(blocking=False):
                return self.send_error(409)
            if parts[1] == "plan":
                plans.pop(i, None)
            messages[i] = (
                "Verificando conexão e identidade…"
                if parts[1] == "enroll"
                else (
                    "Preparando plano…"
                    if parts[1] == "plan"
                    else "Operação em andamento. Atualize o estado para acompanhar."
                )
            )
            auth.event(user["name"], parts[1], str(groups[i]), "requested")
            Thread(target=execute, args=(i, parts[1], user["name"], fields)).start()
            self.send_response(303)
            self.send_header("Location", "/")
            self.end_headers()

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("groups", type=Path, nargs="+")
    parser.add_argument("--journal", type=Path, required=True)
    parser.add_argument("--port", type=int, default=8766)
    parser.add_argument("--auth-db", type=Path, required=True)
    parser.add_argument("--session-minutes", type=int, default=30)
    args = parser.parse_args()
    auth = Auth(args.auth_db, ttl=args.session_minutes * 60)
    with make_server(args.groups, args.journal, args.port, auth) as server:
        server.serve_forever()
