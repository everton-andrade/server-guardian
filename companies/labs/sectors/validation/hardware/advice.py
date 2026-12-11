"""Orientações ao operador a partir do componente observado."""
from html import escape


def advice(title):
    family = title.split()[0]
    if family in {"Rede", "Placa", "Perda"}:
        return "Compare o link dessa interface com o das outras. Confira o cabo e a porta do switch antes de alterar a rota de gestão."
    if family in {"Vídeo", "Adaptador"} and "áudio" not in title:
        return "Confira o cabo e a entrada do monitor ligado a essa placa. Salve o trabalho por uma sessão que continue acessível."
    if family == "Som" or "áudio" in title:
        return "Confira qual saída está selecionada no aplicativo. Se o adaptador USB sumiu, consulte a rota dele no inventário."
    if family in {"Disco", "Armazenamento", "Falha"}:
        return "Se houver erro de leitura, pause as gravações nesse volume e confira uma cópia de segurança antes de tentar reparos."
    if family == "Leitor":
        return "Confira o leitor e a mídia indicados. Se persistir, compare com uma mídia conhecida antes de trocar o leitor."
    if family in {"Entrada", "USB"}:
        return "Localize a rota USB e identifique o periférico atual. Preserve uma segunda forma de entrada antes de testar o cabo."
    return "Confira se o dispositivo reaparece e registre o horário caso a falha se repita."


def usb_table(rows):
    if not rows:
        return ""
    lines = ["<h2>Portas USB observadas</h2><p>Rota informada pelo Debian e dispositivo conectado no momento da coleta. A corrente declarada pelo periférico não mede consumo instantâneo.</p><table><thead><tr><th>Rota</th><th>Periférico</th><th>Corrente declarada</th><th>Sobrecorrências</th></tr></thead><tbody>"]
    for row in rows:
        if row["conectado"] or row["sobrecorrencias"]:
            fields = (row["porta"], row["produto"] or "Sem nome informado", row["corrente_declarada"], row["sobrecorrencias"])
            lines.append("<tr>" + "".join("<td>" + escape(str(field if field is not None else "Indisponível")) + "</td>" for field in fields) + "</tr>")
    return "".join(lines) + "</tbody></table>"
