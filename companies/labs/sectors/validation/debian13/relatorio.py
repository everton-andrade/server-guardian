"""Renderiza em Markdown um resumo do comparar.py e o inventário da execução."""
import json
import sys
from pathlib import Path

LABELS={"A":"Sem aplicação","B":"Endurecido e reiniciado","P":"Rollback de operações e reboot","R":"Checkpoint original restaurado"}
def render(root):
    doc=json.loads((root/"comparacao.json").read_text())
    entries=json.loads((root/"etapas-aplicadas.json").read_text())
    phases=doc["fases"]
    lines=["# Debian 13 CLI — comparação de hardening", "",
           "Ensaio de laboratório sobre a mesma imagem com 100 pedidos sintéticos, API em loopback e SQLite. A fase endurecida reúne o catálogo do broker e operações experimentais de administrador local.", "",
           "| Fase | Lynis | IDs Lynis | Critérios observados | Pedidos íntegros | Alertas dos perfis |",
           "|---|---:|---:|---:|---:|---:|"]
    for k,row in phases.items():
        lines.append(f'| {LABELS[k]} | {row["lynis"]["index"]} | {len(row["lynis"]["ids"])} | {sum(row["checks"].values())}/{len(row["checks"])} | {row["api"]["rows"] if row["api"]["checks"]["authenticated_data"] else "falhou"} | {row["alertas_perfis"]} |')
    lines.extend(["","## O que mudou", "", "| Critério | Sem aplicação | Endurecido | Rollback de operações | Checkpoint |","|---|---|---|---|---|"])
    for criterion in phases["A"]["checks"]:
        values=["atendido" if row["checks"][criterion] else "não atendido" for row in phases.values()]
        lines.append("| "+" | ".join([criterion.replace("_"," ")]+values)+" |")
    lines.extend(["","## Evidência de funcionamento e recuperação",""])
    for k in ("contratos_api","mesmos_dados","deteccao_offline","boots_distintos","restauracao_dos_criterios"):
        lines.append(f'- {k.replace("_"," ")} — {"passou" if doc[k] else "requer investigação"}')
    lines.extend(["","## Escopo e limitações","",f'{sum(e["status"]=="applied" for e in entries)} de {len(entries)} etapas experimentais registraram aplicação. Os cinco controles do broker mantiveram seu fluxo assinado. A comparação abrange o efeito conjunto de pacotes, perfis e configurações. A aplicabilidade e o denominador do Lynis podem variar. O índice é uma medida de configuração nesta VM.',
        "", "O ensaio inclui verificações de acesso, integridade, configuração e disponibilidade e replay de eventos sintéticos. Os testes locais não certificam resistência a intrusão pela internet. PCI, CIS, NIST e ISO seguem com cobertura parcial e o perfil STIG depende de conteúdo aplicável confirmado. DNSSEC/DoT, criptografia do disco, serviços PostgreSQL, GUI e integração com Guardian Response ficaram fora da série SQLite.",
        "", "As duas recuperações são medidas separadamente. P preserva ferramentas instaladas, registros e bases do laboratório. R restaura o disco provisionado anterior. Os relatórios brutos e chaves ficam privados."])
    return "\n".join(lines)+"\n"

if __name__=="__main__":
    print(render(Path(sys.argv[1])),end="")
