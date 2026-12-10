"""SecurityX-oriented Debian review, not certification or complete framework compliance."""
from collections import Counter
from datetime import datetime,timezone
import json
import platform
from pathlib import Path
from companies.platform import host_diagnostics,controls
from .probes import Probes,read_sysctl

REFERENCE=dict(name='CompTIA SecurityX',exam='CAS-005',version='V5',url='https://www.comptia.org/en-us/certifications/securityx/',verified_on='2026-12-10',secondary='Security+ fundamentals, without claiming full exam objective coverage',mapping='Guardian-authored thematic roadmap; not an official benchmark or certification')
DOMAINS={'GRC':'Governança, risco e conformidade','ARCH':'Arquitetura de segurança','ENG':'Engenharia de segurança','OPS':'Operações de segurança'}
MANUAL={
 'GRC':[
  ('GRC-01','Inventário e responsáveis','Inventário de ativos/dados, proprietário, criticidade e classificação revisados.'),
  ('GRC-02','Risco e exceções','Riscos, controles compensatórios, exceções e aceite pelo responsável documentados.'),
  ('GRC-03','Políticas e obrigações','Políticas, retenção, requisitos legais/contratuais e privacidade aplicáveis revisados.'),
  ('GRC-04','Pessoas e treinamento','Responsabilidades, treinamento, terceiros e procedimentos de desligamento comprovados.'),
  ('GRC-05','Mudanças e fornecedores','Aprovação de mudanças, dependências e risco de cadeia de fornecimento revisados.'),
  ('GRC-06','Continuidade e métricas','RTO/RPO, prioridades de recuperação e métricas de segurança aprovados.')],
 'ARCH':[
  ('ARCH-01','Fluxos e segmentação','Diagrama de fluxos, zonas, superfícies expostas e regras mínimas aprovadas.'),
  ('ARCH-02','Identidades e MFA','Ciclo de contas, MFA onde aplicável, privilégios mínimos e acesso de emergência testados.'),
  ('ARCH-03','Criptografia e chaves','TLS, criptografia em repouso, rotação/backup de chaves e recuperação avaliados.'),
  ('ARCH-04','DNSSEC e DNS protegido','Validação DNSSEC real e recuperação testadas; preservar a configuração homologada.'),
  ('ARCH-05','Nuvem e terceiros','Responsabilidade compartilhada, isolamento e contratos de serviços avaliados.'),
  ('ARCH-06','Acesso físico e boot','Proteção física, firmware, Secure Boot e mídia/console de recuperação avaliados.')],
 'ENG':[
  ('ENG-01','Aplicações e dados','Baseline com contratos, APIs e dados sintéticos; comparar antes/depois de cada controle.'),
  ('ENG-02','Configuração por papel','Serviços, portas, permissões e controles aprovados para Controller, Agent ou estação.'),
  ('ENG-03','Software e atualizações','Origem/integridade, dependências, compatibilidade e rollback de atualização verificados.'),
  ('ENG-04','Isolamento e proteção','AppArmor, containers/VMs, fronteiras e restrições da aplicação testados com sua carga.'),
  ('ENG-05','Acesso administrativo seguro','Antes de alterar SSH/PAM/sudo/firewall: console alternativo e segunda sessão testados.'),
  ('ENG-06','Criptografia de disco','Aplicabilidade, implantação e recuperação verificadas; não converter disco automaticamente.')],
 'OPS':[
  ('OPS-01','Backup e restauração','Restauração real de aplicação/dados e chaves com integridade, RTO/RPO e acesso verificados.'),
  ('OPS-02','Persistência e rollback','Reboot real, valor persistente, saúde da aplicação e rollback do controle comprovados.'),
  ('OPS-03','Detecção e resposta','Alertas, fontes de logs, cobertura, triagem, contatos e procedimentos testados.'),
  ('OPS-04','Incidentes e investigação','Exercício autorizado de incidente, contenção, evidências e comunicação realizado.'),
  ('OPS-05','Vulnerabilidades','Correções priorizadas por risco e validação autorizada; cache APT não é auditoria CVE.'),
  ('OPS-06','Revisão de acesso e operação','Revisão periódica de contas, disponibilidade, janelas e procedimentos de recuperação.')],
}


def observe(policy=None,ssh_context=None,*,diagnostics=None,probes=None,release=None,catalog=None,sysctl=None):
    release=platform.freedesktop_os_release() if release is None else release
    document=host_diagnostics(policy,ssh_context) if diagnostics is None else diagnostics
    probe=probes or Probes();reader=sysctl or read_sysctl
    host=document['machines'][0];maintenance=host['maintenance'];diag=host['diagnostics'];findings=[]
    def add(identifier,domain,title,status,evidence,guidance,control=None):
        findings.append(dict(id=identifier,domain=domain,title=title,status=status,evidence=evidence,guidance=guidance,existing_control=control))
    supported=release.get('ID')=='debian' and release.get('VERSION_ID')=='13'
    add('OS-01','ENG','Debian 13 selecionado','ok_observed' if supported else 'unsupported',{'id':release.get('ID'),'version':release.get('VERSION_ID')},'Este roteiro tem foco em Debian 13; não atribuir homologação a outro SO.')
    current=maintenance.get('status')=='available' and maintenance.get('catalog_status')=='current'
    pending=maintenance.get('security_updates');total=maintenance.get('updates')
    current=current and type(total) is int and total>=0 and type(pending) is int and pending>=0
    add('UPD-01','OPS','Atualizações do catálogo local','unknown' if not current else 'attention' if total else 'ok_observed',{'catalog_status':maintenance.get('catalog_status'),'updates':total,'security_updates':pending},'Cache local somente. Revisar atualização em janela, sem apt update/install automático e sem comprovação CVE completa.')
    automatic=maintenance.get('automatic_updates',{});updates=diag['updates']
    add('UPD-02','OPS','Atualizações automáticas','unknown' if not automatic or automatic.get('status')!='available' else 'attention' if updates.get('issues') else 'ok_observed',{'issues':updates.get('issues',[])},'Revisar pacote, timer, última execução e janela. Não ativar sem política de manutenção.')
    add('BOOT-01','OPS','Necessidade de reinício','attention' if maintenance.get('reboot_required') is True else 'unknown',{'reboot_required':maintenance.get('reboot_required')},'Ausência de flag não comprova que o Debian dispense reboot. Autorizar e testar reinício separadamente.')
    access=diag['access'];ssh=access.get('ssh',{});values=ssh.get('values',{})
    complete=ssh.get('status')=='available' and ssh.get('match_context_verified') is True and ssh.get('syntax_valid') is True
    for identifier,title,key,desired in [('SSH-01','SSH: login direto de root','permitrootlogin','no'),('SSH-02','SSH: autenticação por senha','passwordauthentication','no'),('SSH-03','SSH: chaves públicas','pubkeyauthentication','yes')]:
        actual=values.get(key);status='unknown' if not complete or actual is None else 'ok_observed' if actual==desired else 'attention'
        add(identifier,'ARCH',title,status,{'effective_value':actual,'match_context_verified':bool(ssh.get('match_context_verified'))},'Observação não comprova login. Exigir segunda sessão, console alternativo e controle com recuperação antes de mudar acesso.')
    privilege_issues=[s for s in access.get('issues',[]) if s in ('additional_uid_zero','sudo_nopasswd_observed')]
    add('IAM-01','ARCH','Contas e privilégios observados','attention' if privilege_issues else 'unknown' if 'privilege_inventory_partial' in access.get('issues',[]) else 'ok_observed',{'issues':privilege_issues,'inventory_partial':'privilege_inventory_partial' in access.get('issues',[])},'Grupo sudo não é inventário completo. Revisar contas e regras efetivas; não remover privilégios automaticamente.')
    listeners=diag['listeners'];state=listeners.get('status')
    add('NET-01','ARCH','Portas por papel e política','ok_observed' if state=='within_policy' else 'attention' if state=='attention' else 'unknown',{'status':state,'internet_exposure':'not_verified'},'Definir lista aprovada por papel. Listener local não comprova exposição ou proteção externa.')
    integrity=diag['integrity'];issues=integrity.get('issues',[])
    add('FILE-01','ENG','Metadados de arquivos críticos','attention' if 'critical_file_metadata_outside_baseline' in issues else 'unknown' if 'integrity_coverage_partial' in issues else 'ok_observed',{'issues':issues},'Usar o coletor existente; não ler/exportar senhas ou aplicar chmod em massa.')
    journal=integrity.get('journal',{})
    add('LOG-01','OPS','Logs e boot anterior','attention' if journal.get('configured_storage') in ('volatile','none') else 'ok_observed' if journal.get('previous_boot_visible') is True else 'unknown',{'configured_storage':journal.get('configured_storage'),'previous_boot_visible':journal.get('previous_boot_visible')},'Histórico de boot não é teste de reboot novo nem prova de retenção/alerta. Não alterar logging sem avaliar espaço.')
    specs=controls() if catalog is None else catalog
    for item in specs.controls:
        actual=reader(item.parameter)
        add(item.id,'ENG',item.declaration['description'],'unknown' if actual is None else 'ok_observed' if actual==item.desired else 'attention',{'parameter':item.parameter,'value':actual,'desired':item.desired,'persistence':'not_tested'},'Aplicação apenas pelo broker existente, plano aprovado e verificação de saúde, reboot e rollback.',item.id)
    reply=probe('firewall');rules=None
    if reply.get('status')=='observed' and reply.get('exit_code')==0:
        try:rules=len(json.loads(reply['text'])['nftables'])
        except (ValueError,KeyError,TypeError):pass
    add('FW-01','ARCH','Firewall nftables','manual_required' if rules else 'attention' if rules==0 else 'unknown',{'nft_objects':rules,'policy_validated':False},'Regras presentes não comprovam bloqueio correto. Revisar tráfego permitido, acesso alternativo e testar de fora; não aplicar firewall automaticamente.')
    reply=probe('apparmor');parsed=None
    if reply.get('status')=='observed' and reply.get('exit_code')==0:
        try:parsed=json.loads(reply['text'])
        except ValueError:pass
    add('MAC-01','ENG','AppArmor','manual_required' if isinstance(parsed,dict) else 'unknown',{'status_available':isinstance(parsed,dict),'application_coverage_verified':False},'Revisar perfis e modos de execução da aplicação. Presença do AppArmor não é garantia de confinamento adequado.')
    reply=probe('time');clock=reply.get('status')=='observed' and reply.get('exit_code')==0
    add('TIME-01','OPS','Sincronização de relógio','ok_observed' if clock and reply['text'].strip()=='NTPSynchronized=yes' else 'attention' if clock and reply.get('text','').strip()=='NTPSynchronized=no' else 'unknown',{'ntp_synchronized':clock and reply.get('text','').strip()=='NTPSynchronized=yes'},'Conferir fonte e disponibilidade de tempo; não alterar relógio durante operações/evidências.')
    reply=probe('disks');encrypted=None
    if reply.get('status')=='observed' and reply.get('exit_code')==0:
        try:
            def roots(nodes,crypt=False,depth=0):
                if depth>16:raise ValueError('Device nesting limit')
                result=[]
                for node in nodes:
                    current=crypt or node.get('type')=='crypt'
                    if '/' in (node.get('mountpoints') or []):result.append(current)
                    result+=roots(node.get('children',[]),current,depth+1)
                return result
            values=roots(json.loads(reply['text'])['blockdevices']);encrypted=all(values) if values else None
        except (ValueError,KeyError,TypeError,AttributeError):pass
    add('DISK-01','ARCH','Camada crypt na raiz','manual_required' if encrypted is not None else 'unknown',{'root_has_crypt_ancestor':encrypted,'key_recovery_tested':False},'Verificar a arquitetura/ameaças e recuperação de chaves. Não criptografar ou reparticionar o disco automaticamente.')
    reply=probe('container');container=reply.get('status')=='observed' and reply.get('exit_code')==0
    for domain,items in MANUAL.items():
        for identifier,title,needed in items:add(identifier,domain,title,'manual_required',{'required_evidence':needed},'Registrar responsável, data, escopo, resultado e evidência; não marcar como aprovado automaticamente.')
    return dict(schema='sg.debian.security.roadmap.v1',reference=REFERENCE,domains=DOMAINS,created=datetime.now(timezone.utc).isoformat(),mode='read_only',paid_services_used=False,external_transmission=False,os=dict(id=release.get('ID'),version=release.get('VERSION_ID')),container_observed=container,container_detection_available=reply.get('status')=='observed',supported=supported,findings=findings,summary=dict(Counter(f['status'] for f in findings)),certified=False,compliance_score=None,
                scope='Thematic SecurityX roadmap and existing local diagnostics. Not a CompTIA certification, exhaustive exam implementation, CIS benchmark, signed Agent evidence or native OS/reboot acceptance. No changes to SSH, firewall, packages, DNSSEC, crypto, disks or broker.')
