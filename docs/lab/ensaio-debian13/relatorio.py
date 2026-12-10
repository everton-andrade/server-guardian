"""Gera o relatório de uma rodada a partir da saída privada resumida do coletor."""
import json
import sys
from pathlib import Path

def render(data):
    fases = data["fases"]
    labels = {"raw":"Máquina crua","before":"Com API, antes","applied":"Após aplicação","rebooted":"Após reboot","restored":"Após rollback e reboot"}
    txt = ["# Ensaio de hardening do Debian 13 CLI", "",
           "O ensaio compara a mesma máquina e a mesma aplicação, com 100 pedidos sintéticos em SQLite. A coluna de visibilidade indica se a leitura administrativa de símbolos do kernel retornou pelo menos um endereço visível.", "",
           "| Fase | Lynis | IDs de testes Lynis | Alertas Lynis | Símbolos visíveis | Pedidos íntegros |",
           "|---|---:|---:|---:|---|---:|"]
    for phase, label in labels.items():
        row = fases[phase]
        vis = {None:"—",True:"sim",False:"não"}[row.get("kernel_symbols_visible_to_root")]
        txt.append(f'| {label} | {row["index"]} | {row["testes_lynis"]} | {len(row["avisos"])} | {vis} | {row.get("api",{}).get("rows","—")} |')
    txt.extend(["","## Mudanças no sistema", "", "| Parâmetro | Antes | Aplicado | Reboot | Recuperado |","|---|---:|---:|---:|---:|"])
    for key in sorted(fases["before"]["sysctl"]):
        values = [str(fases[p]["sysctl"][key]) for p in ("before","applied","rebooted","restored")]
        txt.append("| " + " | ".join([key]+values) + " |")
    txt.extend(["","## Evidências de aplicação e detecção",""])
    for phase in list(labels)[1:]:
        row=fases[phase]
        api=row["api"]
        detect=row["deteccao"]
        txt.append(f'- {labels[phase]}. HTTP sem token e com token inválido: {api["anonymous_status"]}/{api["invalid_status"]}. Consulta autorizada íntegra: {api["checks"]["authenticated_data"]}. Cópia restaurada e comparada: {api["checks"]["restored_data"]}. Alertas de rajada após um registro, cinco e reentrega: {detect["after_one"]}/{detect["after_five"]}/{detect["after_duplicate"]}.')
    txt.extend(["", "## Achados que ainda exigem atenção", ""])
    row=fases["rebooted"]
    txt.append("IDs de avisos do Lynis após reboot: " + ", ".join(row["avisos"]) + ".")
    if "PKGS-7388" in row["avisos"]:
        txt.append("PKGS-7388 — o Lynis não reconheceu o repositório de segurança. A situação das correções pendentes permanece inconclusiva.")
    if "FIRE-4512" in row["avisos"]:
        txt.append("FIRE-4512 — o Lynis encontrou módulos iptables carregados e nenhuma regra ativa por esse método. A API foi verificada no loopback. A exposição externa do firewall exige outra medição.")
    txt.extend("- "+a["id"]+" — "+a["titulo"] for a in row["atencao"])
    txt.extend(["","Perfis após reboot: " + ", ".join(k+"="+v for k,v in row["perfis"].items())+".",
                "Alertas dos perfis: "+str(len(row["alertas_perfis"]))+".","","## Critérios do ensaio",""])
    txt.extend("- "+key+" — "+("passou" if value else "investigar") for key,value in data["criterios"].items())
    txt.extend(["","## Escopo","", "Versão desta rodada e hashes de entrada no protocolo. O catálogo homologado deste ensaio contém cinco controles locais de kernel. A autenticação HTTP já estava ativa na carga inicial. O alerta SSH foi medido por replay de registros fictícios. A detecção de uma intrusão real, carga de produção, garantia contra invasões e certificação normativa ficam fora da evidência obtida. A instalação do broker permanece após o rollback dos ajustes."])
    return "\n".join(txt)+"\n"

if __name__ == "__main__":
    print(render(json.loads(Path(sys.argv[1]).read_text())),end="")
