"""Versioned inventories and explicitly limited Guardian review tasks."""
import json
from pathlib import Path

DATA=Path(__file__).with_name('data')
ORDER=('cis-l2','stig','nist-high','pci','iso27001','iso27002')
TITLES={'cis-l2':'CIS Debian 13 Level 2 — Server','stig':'DISA STIG — Debian 13: perfil a validar','nist-high':'NIST SP 800-53 — High','pci':'PCI DSS 4.0.1','iso27001':'ISO/IEC 27001:2022','iso27002':'ISO/IEC 27002:2022'}
# Links are supporting observations only, never full clause verification.
CIS_LINKS={'1.5.1':['SG-03-HARDLINKS'],'1.5.4':['SG-03-SUID-DUMPS'],'1.5.5':['SG-03-DMESG'],'1.5.8':['SG-03-KPTR']}
NIST_LINKS={'ac-2':['IAM-01'],'ac-6':['IAM-01'],'au-4':['LOG-01'],'au-8':['TIME-01'],'au-12':['LOG-01'],'cm-6':['SG-03-KPTR','SG-03-DMESG','SG-03-HARDLINKS','SG-03-FIFOS','SG-03-SUID-DUMPS'],'cm-7':['NET-01'],'ia-2':['SSH-01','SSH-02','SSH-03'],'sc-7':['FW-01','NET-01'],'si-2':['UPD-01','UPD-02']}
PCI_TASKS=[
 ('1','Proteções e fluxos de rede',['FW-01','NET-01']),('2','Configurações seguras e inventário',['FILE-01']),('3','Dados de conta armazenados',[]),('4','Criptografia de dados de conta em trânsito',[]),('5','Proteção contra malware',[]),('6','Software seguro e correções',['UPD-01']),('7','Acesso conforme necessidade',['IAM-01']),('8','Identificação e autenticação',['SSH-01','SSH-02','SSH-03']),('9','Proteção física',[]),('10','Logs e monitoramento',['LOG-01','TIME-01']),('11','Testes de segurança',[]),('12','Políticas, terceiros e resposta',[])]
ISO_TASKS={
 'iso27001':[(str(i),title,[]) for i,title in [(4,'Contexto e escopo do SGSI'),(5,'Liderança e responsabilidades'),(6,'Risco, objetivos e tratamento'),(7,'Recursos, competência e registros'),(8,'Operação e plano de tratamento'),(9,'Avaliação, auditoria e revisão'),(10,'Melhoria e ações corretivas')]],
 'iso27002':[('organizational','Controles organizacionais',[]),('people','Controles de pessoas',[]),('physical','Controles físicos',[]),('technological','Controles tecnológicos',['UPD-01','SSH-01','IAM-01','NET-01','FILE-01','LOG-01'])]}


def inventory(profile):
    if profile not in ORDER:raise ValueError('Perfil desconhecido')
    if profile in ('cis-l2','nist-high'):
        value=json.loads((DATA/(profile+'.json')).read_text())
        links=CIS_LINKS if profile=='cis-l2' else NIST_LINKS
        for row in value['requirements']:row['supporting_findings']=links.get(row['id'],[])
        return value
    if profile=='stig':rows=[('select-benchmark','Selecionar benchmark DISA aplicável ao Debian 13, versão, CPE e checklist',[])]
    else:rows=PCI_TASKS if profile=='pci' else ISO_TASKS[profile]
    return dict(profile=profile,scope='Guardian-authored scope/workflow review; not the complete licensed requirements or official checklist',requirements=[dict(id=i,title=t,supporting_findings=f) for i,t,f in rows])
