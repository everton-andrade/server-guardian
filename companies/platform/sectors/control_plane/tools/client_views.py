"""Small server-rendered client views; catalog is shared with the CLI."""

from html import escape as e
import json
import os
from pathlib import Path
import re
from block_catalog import BlockCatalog

IMPACT = {
    "direto_usuario": "Afeta o usuário",
    "direto_operador": "Afeta a administração",
    "indireto_aplicacoes": "Pode afetar aplicações",
}


def impacts(control_id):
    return [b for b in BlockCatalog().blocks.values() if control_id in b["controls"]]


def impact_review(control_id):
    return (
        '<section class="notice"><h2>Impacto esperado</h2>'
        + "".join(
            "<p><strong>"
            + e(IMPACT[b["impact"]])
            + ":</strong> "
            + e(b["explanation"])
            + "</p>"
            for b in impacts(control_id)
        )
        + "<p>A aplicação começa pelo piloto. Estados de reinicialização e recuperação precisam ser conferidos antes de avançar.</p></section>"
    )


def blocks_view(index, token, controls, operator):
    available = {c["control_id"]: c for c in controls}
    out = [
        '<section id="melhorias-'
        + str(index)
        + '"><h2>Escolha uma melhoria</h2><p>Preparar um plano não altera a máquina. Revise o impacto antes de aprovar.</p>'
    ]
    for b in BlockCatalog().blocks.values():
        if b["requires"]:
            continue  # Composite aliases stay in CLI; one reviewed step per web approval.
        out.append(
            "<article><h3>"
            + e(b["title"])
            + "</h3><p><strong>"
            + e(IMPACT[b["impact"]])
            + "</strong></p><p>"
            + e(b["explanation"])
            + "</p>"
        )
        ids = [x for x in b["controls"] if x in available]
        if b["status"] != "catalogado":
            out.append("<p>Em preparação — aplicação indisponível.</p>")
        elif ids and operator:
            options = "".join(
                '<option value="'
                + e(cid)
                + '">'
                + e(available[cid]["description"])
                + "</option>"
                for cid in ids
            )
            out.append(
                f'<form method="post" action="/{index}/plan"><input type="hidden" name="token" value="{e(token)}"><input type="hidden" name="block" value="{e(b["id"])}"><label>Alteração <select name="control">{options}</select></label><button>Revisar esta alteração</button></form>'
            )
        elif not ids:
            out.append("<p>Indisponível neste grupo.</p>")
        out.append("</article>")
    return "".join(out) + "</section>"


def connection_profiles(directory):
    directory = Path(directory)
    if not directory.exists():
        return {}
    if (
        directory.is_symlink()
        or directory.stat().st_uid != os.geteuid()
        or directory.stat().st_mode & 0o077
    ):
        raise ValueError("Diretório de conexões deve ser privado")
    result = {}
    for p in directory.glob("*.json"):
        if (
            not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", p.stem)
            or p.is_symlink()
            or p.stat().st_uid != os.geteuid()
            or p.stat().st_mode & 0o077
            or p.stat().st_size > 16000
        ):
            raise ValueError("Perfil de conexão inválido")
        d = json.loads(p.read_text())
        if set(d) != {
            "name",
            "ssh_config",
            "known_hosts",
            "controller_state",
            "agent_public",
        } or any(not isinstance(v, str) or not v for v in d.values()):
            raise ValueError("Perfil de conexão incompleto")
        if any(not Path(d[k]).is_absolute() for k in d if k != "name"):
            raise ValueError("Use caminhos absolutos no perfil preparado")
        result[p.stem] = d
    return result


def enrollment_view(index, token, profiles, operator):
    if not operator:
        return ""
    options = "".join(
        '<option value="' + e(key) + '">' + e(value["name"]) + "</option>"
        for key, value in profiles.items()
    )
    text = "<section><h2>Adicionar uma máquina</h2><p>O Agent deve estar instalado e a conexão segura preparada pelo administrador. O cadastro confirma uma auditoria assinada antes de salvar.</p>"
    if not profiles:
        return (
            text
            + "<p>Nenhuma conexão preparada disponível. Consulte o guia de primeiro acesso; nenhuma chave será aceita automaticamente.</p></section>"
        )
    return (
        text
        + f'<form method="post" action="/{index}/enroll"><input type="hidden" name="token" value="{e(token)}"><p><label>Conexão verificada <select name="profile">{options}</select></label></p><p><label>Nome da máquina <input name="name" required maxlength="64" pattern="[A-Za-z0-9_-]+"></label></p><button>Verificar e cadastrar</button></form></section>'
    )
