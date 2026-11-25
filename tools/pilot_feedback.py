"""Local pilot feedback. No telemetry, account names, IPs or automatic transmission."""

from datetime import datetime, timezone
from html import escape
import json
from uuid import uuid4

TASKS = {
    "auditar": "Verificar máquinas",
    "entender": "Entender uma melhoria",
    "aplicar": "Aplicar uma melhoria",
    "recuperar": "Conferir recuperação",
}
OUTCOMES = {
    "sozinho": "Consegui sem ajuda",
    "ajuda": "Consegui com ajuda",
    "bloqueado": "Não consegui concluir",
}


class Feedback:
    def __init__(self, auth):
        self.auth = auth
        with auth.connect() as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS pilot_feedback (id TEXT PRIMARY KEY, created TEXT NOT NULL, document TEXT NOT NULL)"
            )

    def submit(self, form):
        fields = {"task", "outcome", "rating", "confusing", "useful", "next", "consent"}
        if set(form) != fields or any(not isinstance(v, str) for v in form.values()):
            raise ValueError("Formulário inválido")
        if (
            form["consent"] != "yes"
            or form["task"] not in TASKS
            or form["outcome"] not in OUTCOMES
            or form["rating"] not in ["1", "2", "3", "4", "5"]
        ):
            raise ValueError(
                "Escolha as opções do formulário e confirme o armazenamento local"
            )
        if any(len(form[k]) > 300 for k in ["confusing", "useful", "next"]):
            raise ValueError("Use até 300 caracteres por comentário")
        document = {k: v for k, v in form.items() if k != "consent"}
        document.update(
            id=str(uuid4()),
            created=datetime.now(timezone.utc).isoformat(),
            build="piloto-interface-20261123",
        )
        with self.auth.connect() as db:
            if db.execute("SELECT count(*) FROM pilot_feedback").fetchone()[0] >= 1000:
                raise ValueError(
                    "Limite local de feedback atingido; revise e arquive os registros"
                )
            db.execute(
                "INSERT INTO pilot_feedback VALUES (?,?,?)",
                (document["id"], document["created"], json.dumps(document)),
            )
        return document["id"]

    def export(self):
        with self.auth.connect() as db:
            rows = [
                json.loads(row[0])
                for row in db.execute(
                    "SELECT document FROM pilot_feedback ORDER BY created,id"
                )
            ]
        return dict(
            schema_version=1,
            scope="Local pilot feedback; review free text before sharing",
            feedback=rows,
        )


def render(token, style, operator, feedback, saved=False):
    e = escape
    options = (
        lambda items: '<option value="" disabled selected>Selecione</option>'
        + "".join(
            '<option value="' + e(k) + '">' + e(v) + "</option>"
            for k, v in items.items()
        )
    )
    page = f'<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Conte sua experiência</title><style>{style}</style><main><a href="/">Voltar ao painel</a><h1>Como foi usar o Guardian?</h1><p>Leva cerca de dois minutos. Não informe senhas, chaves, nomes de clientes ou dados confidenciais. Nada é enviado automaticamente.</p>'
    if saved:
        page += '<p role="status">Feedback salvo neste Controller. Obrigado!</p>'
    page += f'<form method="post" action="/feedback"><input type="hidden" name="token" value="{e(token)}"><p><label>O que tentou fazer? <select required name="task">{options(TASKS)}</select></label></p><p><label>Conseguiu concluir? <select required name="outcome">{options(OUTCOMES)}</select></label></p><p><label>Facilidade (1 = muito difícil; 5 = muito fácil) <select required name="rating">{options({str(i):str(i) for i in range(1,6)})}</select></label></p>'
    for key, title in [
        ("confusing", "Onde você ficou em dúvida?"),
        ("useful", "O que foi mais útil?"),
        ("next", "Qual melhoria você precisa primeiro?"),
    ]:
        page += f'<p><label>{title}<br><textarea name="{key}" maxlength="300" rows="3" style="max-width:100%;width:32rem;font:inherit"></textarea></label></p>'
    page += '<p><label><input type="checkbox" name="consent" value="yes" required> Concordo em salvar este feedback localmente para avaliação do piloto.</label></p><button>Salvar meu feedback</button></form>'
    if operator:
        rows = feedback.export()["feedback"]
        page += f'<h2>Feedback do piloto</h2><p>{len(rows)} respostas. Revise os comentários antes de compartilhar.</p><a href="/feedback/export">Exportar JSON</a>'
        for row in rows:
            page += (
                "<article><h3>"
                + e(TASKS[row["task"]])
                + "</h3><p>"
                + e(OUTCOMES[row["outcome"]])
                + " · Facilidade "
                + e(row["rating"])
                + "/5</p>"
                + "".join(
                    "<p><strong>" + e(title) + ":</strong> " + e(row[key]) + "</p>"
                    for key, title in [
                        ("confusing", "Dúvida"),
                        ("useful", "Utilidade"),
                        ("next", "Prioridade"),
                    ]
                )
                + "</article>"
            )
    return page + "</main></html>"
