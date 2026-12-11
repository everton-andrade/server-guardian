"""Build a human-readable and machine-readable three-phase report."""
import argparse
import json
from pathlib import Path
from xml.etree import ElementTree

ROLES = {"debian-desktop":"Debian 13 Desktop", "ubuntu-server":"Ubuntu Server 24.04", "ubuntu-desktop":"Ubuntu Desktop 24.04"}
PHASES = ("antes", "ativo", "ativo-refinado", "restaurado")


def load(path):
    return json.loads(path.read_text()) if path.is_file() else {}


def summary(folder):
    data = {}
    score = load(folder/"indice.json")
    if score:
        data.update(score)
        lines = (folder/"audit.dat").read_text().splitlines()
        for tag in ("tests_executed", "tests_skipped"):
            data[tag] = sum(bool(test) for test in next((s.split("=",1)[1] for s in lines if s.startswith(tag+"=")),"").split("|"))
        for tag in ("warning", "suggestion"):
            data[tag] = [s.split("=",1)[1].split("|",2)[:2] for s in lines if s.startswith(tag+"[]=")]
    for key in ("ssh", "api", "api-final", "aceitacao", "sessao", "persistencia-independente"):
        if (folder/(key+".json")).is_file():data[key]=load(folder/(key+".json"))
    for key in ("sensor", "incidente", "incidente-suplementar"):
        if not (folder/(key+".json")).is_file():continue
        doc=load(folder/(key+".json"))
        data[key]={"exit":doc["exit"]}
        if doc["exit"]==0:data[key].update(json.loads(doc["output"]))
        else:data[key]["error"]=doc["error"]
    recovery=load(folder/"recuperacao.json")
    if recovery:
        data["recovery"]=[{k:x[k] for k in ("cenario","decisao","esperado_confirmado","ms_ate_conferencia")} for x in recovery["data"]]
    if (folder/"junit.xml").is_file():
        suites=ElementTree.parse(folder/"junit.xml").iter("testsuite")
        entries=list(suites)
        data["contracts"]={k:sum(int(s.get(k,0)) for s in entries) for k in ("tests","errors","failures","skipped")}
    return data


def generate(out):
    matrix={name:{phase:summary(out/name/phase) for phase in PHASES} for name in ROLES}
    regression=load(out/"regressao/tiers.json")
    target=86
    doc=dict(roteiro="Guardian Três Fases",meta_lynis=target,ambientes=matrix,regressao=regression)
    native={}
    for name in ROLES:
        dest=out/name
        native[name]={
            'native':load(dest/'defesa-nativa-confirmada.json') or load(dest/'defesa-nativa.json'),
            'schedule':load(dest/'integridade-agendada.json'),
            'package_rollback':load(dest/'pacotes-restaurados.json'),
            'active_link':load(dest/'ativo/intermaquinas.json'),
            'restored_link':load(dest/'restaurado/intermaquinas.json'),
        }
    doc['evidencias_adicionais']=native
    validation={}
    for name,phases in matrix.items():
        role={}
        for phase,m in phases.items():
            api=m.get('api-final',{})
            contracts=m.get('contracts',{})
            if not m.get('aceitacao'):
                role[phase]={'estado':'pendente'}
                continue
            tests={
                'suite': m['aceitacao'].get('suite_exit')==0,
                'ssh': m['aceitacao'].get('ssh_passed') is True,
                'api': api.get('rows')==100 and api.get('anonymous_status')==401 and api.get('invalid_status')==401 and bool(api.get('checks')) and all(api['checks'].values()),
                'dados_preservados': bool(api.get('sha256')) and api['sha256']==phases['antes'].get('api-final',{}).get('sha256'),
                'contratos': contracts.get('tests',0)>0 and contracts['errors']==contracts['failures']==contracts['skipped']==0,
                'sensor': m.get('sensor',{}).get('passed') is True,
                'recuperacao':len(m.get('recovery',[]))==6 and all(x['esperado_confirmado'] for x in m['recovery']),
                'incidente':m.get('incidente',{}).get('exit')==0,
            }
            if name.endswith('desktop'):
                tests['sessao_grafica']=m.get('sessao',{}).get('passed') is True
            role[phase]={'estado':'aprovado' if all(tests.values()) else 'revisar', 'verificacoes':tests}
        validation[name]=role
    doc['validacao_funcional']=validation
    (out/"resumo.json").write_text(json.dumps(doc,indent=2,ensure_ascii=False))
    rows=["# Guardian Três Fases","","| Ambiente | Antes | Ativo inicial | Ativo refinado | Após rollback | Ganho | Meta de 86 |","|---|---:|---:|---:|---:|---:|---|"]
    for name, phases in matrix.items():
        a,interim,b,c=[phases[p].get("index") for p in PHASES]
        cells=[ROLES[name],*[str(v) if v is not None else "Pendente" for v in (a,interim,b,c)],f"{b-a:+}" if None not in (a,b) else "—","Pendente" if b is None else ("Atingida" if b>=target else f"Faltam {target-b} pontos")]
        rows.append("| "+" | ".join(cells)+" |")
    rows+=["","## Aceitação funcional","", "A bateria confere acesso SSH, integridade da API entre fases, contratos, sensor, recuperação e consulta do incidente. No Desktop também exige sessão gráfica. Um resultado para revisar mantém a falha original visível.","","| Ambiente | Fase | Resultado | Verificações a revisar |","|---|---|---|---|"]
    for name,phases in validation.items():
        for phase,v in phases.items():
            missing=", ".join(k for k,b in v.get("verificacoes",{}).items() if not b)
            rows.append(f"| {ROLES[name]} | {phase} | {v['estado']} | {missing or '—'} |")
    rows+=["","## Verificações em execução real e exercícios sintéticos","","| Ambiente e fase | Chave SSH desconhecida | Chave autorizada | API com 100 registros | Alerta no replay | Contratos com falha/erro |","|---|---|---|---|---|---|"]
    for name,phases in matrix.items():
        for phase,m in phases.items():
            ssh=m.get("ssh",{});api=m.get("api-final",{});sensor=m.get("sensor",{});contracts=m.get("contracts",{})
            rows.append("| "+" | ".join([ROLES[name]+" · "+phase,
                f"Recusada em {ssh['elapsed_s']:.2f} s" if ssh.get("untrusted_key_denied") else "Sem comprovação",
                "Aceita" if ssh.get("authorized_key_accepted") else "Sem comprovação",
                "Íntegra" if api.get("rows")==100 and all(api["checks"].values()) else "Sem comprovação",
                f"{sensor['alert_ms']:.1f} ms" if sensor.get("passed") else "Sem comprovação",
                f"{contracts['failures']+contracts['errors']} de {contracts['tests']}" if contracts else "Pendente"])+" |")
    rows += ["","O sensor recebeu registros de journal fictícios. O tempo é de processamento local. A negativa SSH foi medida de ponta a ponta com uma chave inédita e uma conexão de controle autorizada. As fases reutilizam a aplicação fictícia e o mesmo perfil Lynis. A recuperação foi medida em arquivos sintéticos.","","## Sugestões do Lynis com o perfil ativo",""]
    for name,phases in matrix.items():
        m=phases["ativo-refinado"]
        rows += ["### "+ROLES[name],""]+[f"- **{s[0]}** — {s[1]}" for s in m.get("warning",[])+m.get("suggestion",[]) if len(s)>1]+[""]
    rows+=["## Integridade, auditoria e recuperação",""]
    for name,item in native.items():
        checks=item["native"]; aide=checks.get("aide",{});audit=checks.get("kernel_audit",{})
        packages=item["package_rollback"]
        rows.append(f"**{ROLES[name]}**")
        rows.append("")
        if aide:rows.append(f"- AIDE sob demanda: diferença detectada = {aide['detected']}, conferência em {aide['ms_on_demand']} ms, restauração íntegra = {aide['restored']}.")
        if audit:rows.append(f"- Auditoria pelo kernel: registro encontrado = {audit['recorded']}, tempo até localização = {audit.get('ms')} ms, contador de eventos perdidos = {audit.get('lost')}.")
        if packages:rows.append(f"- Inventário original de pacotes e versões restaurado = {packages['published_package_inventory_restored']}.")
        rows.append("")
    rows+=["## Continuidade do incidente",""]
    for name,phases in matrix.items():
        for phase,m in phases.items():
            if m.get("incidente",{}).get("exit") not in (None,0):
                rows.append(f"- {ROLES[name]}, {phase}. O serviço recusou a sessão original do operador. A prova de consulta pela sessão original falhou.")
            independent=m.get("persistencia-independente",{})
            if independent:
                rows.append(f"- {ROLES[name]}, {phase}. Conferência independente dos registros: "+", ".join(k+"="+str(v) for k,v in independent["verificacoes"].items())+".")
            extra=m.get("incidente-suplementar",{})
            if extra:
                rows.append(f"- {ROLES[name]}, {phase}. Caso suplementar pelo fluxo de autenticação do operador: "+extra.get("status","erro")+".")
    rows.append("")
    apt=load(out/"debian-desktop/apt-verificacao.json")
    if apt:
        rows+=["## Atualizações no Debian","",f"O APT reconheceu trixie-security no arquivo debian.sources. A simulação com índices assinados encontrou {apt['candidates_matching_security_origin']} candidatos da origem de segurança: "+", ".join(apt["security_packages"])+". A bateria preservou as versões originais para comparar o rollback.",""]
    rows+=["Os pacotes de defesa e os ajustes de laboratório são identificados nos resultados de cada máquina. A medição por demanda do AIDE e o registro do kernel não demonstram isolamento automático de um endpoint. A experiência usa VMs, arquivos sintéticos, uma API em loopback e comparações de integridade. Os limites de memória dos desktops foram ajustados durante a preparação; os tempos são observações desta bancada.", ""]
    rows+=["## Referência histórica e bancada","", "O resultado histórico de 86 foi obtido em outro Ubuntu Server, com PostgreSQL, AIDE de escopo mais amplo e ajustes específicos nos serviços. Neste roteiro, cada VM usa a mesma API SQLite de 100 pedidos e o Lynis padrão. A nota de uma máquina deve ser comparada à sua própria referência.", "", "O Ubuntu Desktop usa a imagem cloud oficial do Ubuntu 24.04 com o ambiente GNOME instalado a partir dos repositórios da distribuição. O Debian Desktop usa XFCE.", ""]
    (out/"RELATORIO.md").write_text("\n".join(rows)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("output",type=Path)
    generate(p.parse_args().output)
