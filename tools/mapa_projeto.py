"""Gera o mapa de navegação a partir do índice Git e dos fluxos documentais."""
import argparse
from collections import defaultdict
from dataclasses import dataclass, field
import os
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import quote, unquote

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from holding.cli import ROUTES
from holding.layout import layout
from holding.registry import owner

MAP = ROOT / "docs/mapa"
AREAS = {
    ".github": "Verificar mudanças e distribuir versões pelo GitHub Actions",
    "blocks": "Compor blocos de controles e suas dependências",
    "companies": "Localizar a empresa responsável por cada setor",
    "controls": "Definir, contribuir e homologar controles versionados",
    "docs": "Consultar guias, contratos operacionais e resultados dos ensaios",
    "hardening": "Instalar componentes privilegiados e conferir os ciclos publicados",
    "holding": "Resolver propriedade, caminhos de compatibilidade e contratos entre empresas",
    "intelligence": "Consultar contexto de manutenção e estado da validação",
    "lab": "Preparar convidados, aplicar perfis experimentais e medir recuperação",
    "modules": "Consultar módulos numerados e seus pontos de compatibilidade",
    "platforms": "Identificar sistemas operacionais e perfis suportados",
    "provisioning": "Preparar a instalação e os serviços do sistema",
    "release": "Consultar metadados, artefatos e aceitação das versões",
    "sg-module00-controller-agent-v0.1": "Comunicar Controller e Agent pelo protocolo SG00",
    "tests": "Verificar comportamento, isolamento, integração e recuperação",
    "tools": "Acessar ferramentas de operação, validação e manutenção",
}
ENTRIES = {
    "LOCAL": "guardian-iniciar.sh guardian.py Iniciar_Guardian.desktop",
    "HARD": "guardian-executar.py guardian-ops.py guardian-blocos.py",
    "SAAS": "guardian-saas.py", "TREINO": "guardian-training-demo.py",
    "LAB": "guardian-acceptance.py lab.sh Vagrantfile", "EVENTO": "guardian-eventos.py",
    "AUDIT": "guardian-diagnostics.py guardian-security.py guardian-security.sh guardian-profiles.py guardian-standards.py guardian-usg.py",
    "VERSAO": "guardian-test.py guardian-install.py guardian-setup.py guardian-version.py guardian-dev.py guardian-holding.py guardian-platform.py",
    "MIG": "guardian-migrate.py", "BATERIA": "guardian-verify.py",
}
DESCRIPTIONS = {
    "audit": "Auditar configurações e evidências", "commerce": "Licenciamento e simulação financeira",
    "labs": "Construir bancadas e reproduzir ensaios", "pentest": "Catalogar cenários defensivos",
    "platform": "Operar o sistema, Controller, Agent e serviços SaaS", "response": "Atender incidentes autorizados",
    "sectors": "Organizar as implementações da empresa", "assurance": "Verificar garantias e artefatos",
    "compliance": "Avaliar critérios de conformidade", "debian_security": "Diagnosticar a postura do Debian",
    "diagnostics": "Coletar observações para diagnóstico", "evidence": "Produzir ou conservar evidência verificável",
    "billing": "Simular mensalidades e reconciliação", "invoicing": "Registrar documentos fiscais simulados",
    "license_presentation": "Apresentar o estado da licença", "acceptance": "Executar verificações de aceitação",
    "replicas": "Preparar réplicas a partir de um perfil revisado", "scenario": "Revisar cenários do cliente",
    "synthetic": "Gerar dados fictícios por setor", "validation": "Validar operações ou documentos",
    "hardware": "Ensaiar falhas de periféricos virtuais", "debian13": "Homologar hardening Debian",
    "referencias": "Executar verificações locais comparáveis", "response45": "Validar resposta e recuperação",
    "vigilia": "Registrar observações de integridade", "scenarios": "Definir cenários e critérios de observação",
    "control_plane": "Operar frota, planos e campanhas", "interface": "Orientar e apresentar resultados ao operador",
    "people": "Administrar treinamento de pessoas", "saas": "Operar serviços e organizações",
    "standards": "Selecionar normas e prioridades", "incidents": "Registrar e acompanhar casos",
    "adapters": "Adaptar entradas e integrações do módulo", "models": "Representar dados do domínio",
    "cli": "Receber comandos do operador", "views": "Exibir resultados", "reports": "Gerar ou guardar relatórios",
    "fixtures": "Fornecer dados controlados de teste", "contracts": "Definir interfaces e contratos",
    "block02": "Implementar o contrato do bloco 02", "detectors": "Detectar o estado do controle",
    "kernel_baseline": "Conciliar o estado de referência do kernel", "planners": "Preparar planos para revisão",
    "policies": "Definir políticas aceitas", "privileged_read": "Verificar leituras privilegiadas",
    "module_01": "Apresentação e modelos", "module_02": "Diagnóstico de inventário", "module_03": "Hardening do sistema",
    "module_07": "Evidências", "module_08": "Licenciamento SG08", "workflows": "Definir os jobs de CI",
    "benchmarks": "Comparar controles contribuídos", "homologation": "Guardar declarações de homologação por versão",
    "templates": "Disponibilizar modelos para contribuição", "generated": "Consultar documentação gerada",
    "mapa": "Navegar por pastas e operações", "security": "Consultar critérios de segurança",
    "qualifications": "Consultar resultados de homologação por cenário", "reference_api": "Exercitar a API da bancada",
    "migrations": "Evoluir o esquema de dados", "activation": "Ativar licenças", "crypto": "Verificar assinaturas",
    "distribution": "Distribuir documentos de licença", "renewal": "Renovar licenças", "revocation": "Revogar licenças",
    "servers": "Representar servidores licenciados", "assets": "Fornecer recursos de provisionamento",
    "systemd": "Instalar unidades do sistema", "lib": "Compartilhar rotinas de provisionamento",
    "artifacts": "Guardar artefatos de distribuição versionados", "downloads": "Guardar entregas disponíveis",
    "sg00": "Implementar o protocolo Controller–Agent", "server_guardian_core": "Compartilhar componentes do núcleo",
    "data": "Armazenar referências e licenças dos perfis de conformidade",
    "examples": "Consultar exemplos da API pública do Labs",
    "ensaio-debian13": "Repetir a comparação Debian com uma API e dados sintéticos",
    "evidencias": "Consultar medições de hardening por sistema",
    "testes-frota": "Conferir ensaios de operações em grupo",
    "acceptance-results": "Consultar a matriz de aceitação da versão",
    "training": "Preparar e avaliar exercícios educativos", "usg_integration": "Preparar e importar avaliações USG",
}
EVIDENCE = {"api":"contratos da API", "persistence":"persistência após reboot", "audio":"áudio virtual",
            "screenshots":"capturas da sessão gráfica", "gui":"sessão gráfica", "modes":"modos de aplicação",
            "faults":"falhas induzidas", "regression":"regressão de software", "regressao":"regressão de software",
            "antes":"referência inicial", "ativo":"perfil ativo", "revertido":"recuperação"}

@dataclass
class Flow:
    code: str
    title: str
    actor: str
    scope: str
    sources: str
    steps: dict = field(default_factory=dict)


def inventory():
    raw = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT)
    files = [Path(os.fsdecode(p)) for p in raw.split(b"\0") if p]
    dirs = defaultdict(set)
    for path in files:
        for parent in path.parents:
            if parent != Path("."):
                dirs[parent].add(owner(path))
    return files, dirs


def flows():
    result = {}
    for line in (MAP / "operacoes.tsv").read_text().splitlines():
        if not line or line.startswith("#"):
            continue
        key, *fields = line.split("\t")
        if re.fullmatch("[A-Z]+", key):
            if key in result:
                raise ValueError(f"Operação repetida: {key}")
            current = result[key] = Flow(key, *fields)
        else:
            if not re.fullmatch(r"[0-9]{3}", key) or key in current.steps or len(fields) != 4:
                raise ValueError(f"Etapa inválida: {line}")
            current.steps[key] = fields
    for flow in result.values():
        for _, _, _, targets in flow.steps.values():
            for edge in targets.split(";"):
                if edge != "-" and edge.partition("=")[0] not in flow.steps:
                    raise ValueError(f"Destino desconhecido: {flow.code} {edge}")
    return result


def link(path, label=None):
    path = ROOT / path
    if not path.exists():
        raise ValueError(f"Caminho ausente: {path}")
    return f"[{label or path.relative_to(ROOT)}]({quote(os.path.relpath(path, MAP), safe='/.-_')})"


def purpose(path, files):
    if len(path.parts) == 1:
        return AREAS[path.name]
    if path.parts[:2] in (("docs","qualifications"), ("release","acceptance-results")) and len(path.parts)>2:
        series = path.parts[2] if path.parts[0]=="docs" else "aceitação de versão"
        detail = EVIDENCE.get(path.name, path.name.replace("-", " "))
        return f"Resultados de {series} · {detail}"
    if path.parts[:2] == ("hardening","evidencias") and len(path.parts) == 3:
        return f"Conferir aplicação e rollback medidos em {path.name}"
    if path.parts[0] == "tests":
        return "Dados controlados para testes" if "fixtures" in path.parts else f"Verificar os contratos de {path.name}"
    if path.parts[:2] == ("docs","saas"):
        return "Consultar guias e exemplos dos serviços ao cliente"
    if path.name in DESCRIPTIONS or path.name in AREAS:
        return DESCRIPTIONS.get(path.name) or AREAS[path.name]
    samples = [p.name for p in files if p.parent == path][:2]
    return "Consultar " + (", ".join(samples) if samples else path.name.replace("-", " "))


def flow_page(flow):
    lines = [f"# {flow.title}", "", f"**{flow.code} · {flow.actor}.** {flow.scope}.",
             "", "[Voltar às operações](README.md#operacoes)", "", "```mermaid", "flowchart TD"]
    actors = {
        "HARD-030":"Operador", "HARD-040":"Controller, Agent e broker", "HARD-060":"Operador e Controller",
        "BROKER-010":"Controller", "BROKER-020":"Agent", "BROKER-030":"Broker", "BROKER-040":"Broker",
        "BROKER-050":"Controller", "RESP-010":"Equipe Response", "RESP-030":"Response e Agent",
        "RESP-050":"Operador", "TREINO-020":"Gestor", "TREINO-040":"Participante e gestor",
        "DADOS-020":"Cliente ou operador", "REPLICA-040":"Operador do Labs",
        "LAB-040":"Operador do Labs", "LAB-060":"Operador do Labs",
    }
    rows = []
    for key, (action, item, evidence, targets) in flow.steps.items():
        lines.append(f'    N{key}["{flow.code}-{key} · {action}"]')
        exits = []
        for edge in targets.split(";"):
            if edge == "-":
                continue
            dest, _, condition = edge.partition("=")
            arrow = f" -->|{condition}| " if condition else " --> "
            lines.append(f"    N{key}{arrow}N{dest}")
            exits.append(f"{condition} → {dest}" if condition else dest)
        rows.append(f'| {flow.code}-{key} · {action} | {actors.get(flow.code+"-"+key, flow.actor)} | {item} | {evidence} | {", ".join(exits) or "Fim"} |')
    lines += ["```", "", "## Etapas para consulta", "", f"Responsável pelo fluxo: **{flow.actor}**.",
              "", "| Etapa | Quem atua | Entrada | Evidência ou saída | Próxima etapa |", "|---|---|---|---|---|", *rows,
              "", "## Implementação e roteiro", "", *["- "+link(p) for p in flow.sources.split()]]
    return "\n".join(lines)+"\n"


def folder_diagrams(parts):
    """Keep each chart readable on mobile, including branches continued across charts."""
    ids = {path: f"D{i}" for i, path in enumerate(parts)}
    lines = ["## Árvore visual", ""]
    for offset in range(0, len(parts), 18):
        group = parts[offset:offset + 18]
        context = sorted({ancestor for path in group for ancestor in (path, *path.parents)
                          if ancestor in ids})
        lines += [f"<details><summary>{group[0]} até {group[-1]}</summary>", "", "```mermaid", "flowchart TD"]
        for path in context:
            lines.append(f'    {ids[path]}["{path.name}"]')
            if path.parent in ids:
                lines.append(f"    {ids[path.parent]} --> {ids[path]}")
        lines += ["```", "", "</details>", ""]
    return lines


def pages():
    files, dirs = inventory()
    operations = flows()
    redirects = layout()["redirects"]
    result = {}
    roots = sorted(p.name for p in dirs if len(p.parts)==1)
    index = ["# Mapa do Server Guardian", "", "[Encontrar uma pasta](#pastas) · [Entender uma operação](#operacoes) · [Escolher um lançador](#lancadores)",
             "", "Mapa documental. Os códigos identificam etapas para conversas, testes e relatórios. O estado real de uma execução fica no respectivo recibo, journal ou relatório.",
             "", '<a id="pastas"></a>', "## Encontrar uma pasta", "",
             f"**{len(dirs)} pastas versionadas em {len(roots)} ramos.** A revisão de partida foi `e268d0f`. A contagem inclui a pasta deste mapa. Cada ramo lista todos os seus descendentes por caminho completo.",
             "", "| Ramo | Pastas | Finalidade |", "|---|---:|---|"]
    split = index.index('<a id="pastas"></a>')
    index[split:split] = [
        "## Como as partes se encontram", "", "```mermaid", "flowchart TD",
        '    U["Operador"] --> C["Platform · Controller"]',
        '    C -->|pedido autorizado| A["Agent e broker no alvo"]',
        '    A -->|resultado e recibo| C',
        '    L["Labs · VM com aplicação fictícia"] -->|antes, ativo e restaurado| V["Audit · avaliação e evidências"]',
        '    T["Pentest · critérios dos cenários"] --> L',
        '    C -->|observações da máquina| R["Response · caso autorizado"]',
        '    M["Commerce · licença e cobrança simulada"] -->|situação do plano| C',
        "```", "", "Para seguir uma mudança em uma frota, comece em [Cadastrar máquinas](fluxo-frota.md), passe por [Revisar a campanha](fluxo-hard.md) e abra [Executar pelo broker](fluxo-broker.md). Para conferir a segurança em uma VM, siga [Homologar Debian](fluxo-lab.md).", "",
    ]
    aliases = defaultdict(list)
    for old,new in sorted(redirects.items()):
        aliases[Path(old).parent].append((old,new))
    for top in roots:
        parts = sorted(p for p in dirs if p.parts[0] == top)
        filename = "pastas-"+top.lstrip(".")+".md"
        index.append(f"| [{top}]({filename}) | {len(parts)} | {AREAS[top]} |")
        lines = [f"# Pastas de {top}", "", "[Voltar ao mapa](README.md#pastas)", "",
                 "Cada linha mostra o caminho, sua finalidade e a empresa responsável pelos arquivos desse ramo.", ""]
        lines += folder_diagrams(parts)
        for path in parts:
            if len(path.parts)==2:
                lines += ["", f"## {path.name}", ""]
            lines.append(f"- {link(path)} — {purpose(path, files)}. **{', '.join(sorted(dirs[path]))}**.")
            if path in aliases:
                lines += ["", "<details><summary>Entradas de compatibilidade e implementações mantidas</summary>", ""]
                lines += [f"- {link(old)} → {link(new)}" for old,new in aliases[path]]
                lines += ["", "</details>", ""]
        result[filename] = "\n".join(lines).rstrip()+"\n"
    index += ["", '<a id="operacoes"></a>', "## Entender uma operação", "",
              "Siga as setas ou leia a tabela equivalente em cada página. Os números indicam destinos dentro da mesma operação.",
              "", "| Fluxo | Responsável | Uso |", "|---|---|---|"]
    for flow in operations.values():
        filename = f"fluxo-{flow.code.lower()}.md"
        result[filename] = flow_page(flow)
        index.append(f"| [{flow.code} · {flow.title}]({filename}) | {flow.actor} | {flow.scope} |")
    index += ["", '<a id="lancadores"></a>', "## Escolher um lançador", ""]
    known = set()
    route_flows = {
        "platform": {"standards":"AUDIT", "saas":"SAAS", "hardening":"HARD", "diagnose":"AUDIT", "version":"VERSAO"},
        "labs": {"scenario":"DADOS", "data":"DADOS", "manage":"LAB", "replica":"REPLICA"},
        "audit": {"profiles":"AUDIT", "security":"AUDIT", "diagnose":"AUDIT", "qualification":"LAB"},
        "commerce": {"distribution":"LIC", "billing":"COBR"},
        "response": {"web":"RESP", "incidents":"RESP"}, "pentest":{"catalogo":"PENT"},
    }
    for company, routes in ROUTES.items():
        if set(route_flows[company]) != set(routes):
            raise ValueError(f"Revisar os fluxos das rotas de {company}")
        links = [f"[`{name}`](fluxo-{route_flows[company][name].lower()}.md)" for name in routes]
        index.append(f"- `python3 -m companies.{company}` — "+", ".join(links))
    index += ["", "### Arquivos de entrada na raiz", ""]
    for code, names in ENTRIES.items():
        paths = [p.replace("Iniciar_Guardian","Iniciar Guardian") for p in names.split()]
        known.update(paths)
        index.append(f"- [{operations[code].title}](fluxo-{code.lower()}.md) — "+", ".join(link(p) for p in paths))
    index += ["", "## Qual resultado posso apresentar?", "",
              "- **Homologação em VM.** Na referência Debian 13, o CLI mediu 84 e o XFCE mediu 79 no Lynis. Consulte o [escopo, reboot e rollback](../qualifications/REFERENCIAS-DEBIAN.md).",
              "- **Operação disponível.** O cadastro de clientes, a consulta de diagnósticos e a triagem dependem do papel, do escopo autorizado e das máquinas cadastradas.",
              "- **Simulação.** Cobrança e emissão fiscal usam registros fictícios. As integrações reais continuam pendentes. O preparo de réplica entrega arquivos para o Labs testar.",
              "- **Referências históricas.** Os ramos Ubuntu e Rocky conservam os resultados da versão e da bancada que produziram cada relatório."]
    missing = {p.name for p in files if len(p.parts)==1 and p.name.startswith("guardian")}-known
    if missing:
        raise ValueError(f"Lançadores sem fluxo: {sorted(missing)}")
    index += ["", "## Manter o mapa", "", "Edite as etapas em "+link(MAP/"operacoes.tsv")+". Preserve cada par operação–número ao alterar uma descrição. Acrescente números intermediários para novas etapas.",
              "", "Após adicionar arquivos ao índice Git, execute `python3 tools/mapa_projeto.py`. Use `python3 tools/mapa_projeto.py --check` para conferir cobertura, navegação e destinos. Os diretórios locais de cache e os estados privados do operador ficam fora do inventário versionado."]
    result["README.md"] = "\n".join(index)+"\n"
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    check = parser.parse_args().check
    output = pages()
    for name, body in output.items():
        path = MAP/name
        if check:
            if not path.is_file() or path.read_text()!=body:
                raise SystemExit(f"Mapa desatualizado: {name}")
        else:
            path.write_text(body)
    for name, body in output.items():
        for target in re.findall(r"\]\(([^)]+)\)", body):
            location, _, anchor = unquote(target).partition("#")
            path = MAP/(location or name)
            if not path.exists() or (anchor and f'id="{anchor}"' not in path.read_text()):
                raise SystemExit(f"Link inválido em {name}: {target}")
    if set(p.name for p in MAP.glob("*.md")) != set(output):
        raise SystemExit("Confira páginas antigas ou ausentes em docs/mapa")
    print(f"{len(output)} páginas conferidas")

if __name__=="__main__":
    main()
