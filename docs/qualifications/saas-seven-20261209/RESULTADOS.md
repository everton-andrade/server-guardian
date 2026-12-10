# Sete melhorias SaaS — 0.4.0-dev.4

**Implementadas no CLI do Controller, com validação local aprovada. Homologação remota nativa continua pendente.** Nenhuma VM foi criada/iniciada, nenhum hardening privilegiado real ou reboot foi executado e nada foi publicado no GitHub.

## Resultado dos testes

- **1.820 testes passaram, 0 falharam, 3 skips**, em 32,059 s no executor; Python 3.12 do ambiente de testes.
- **33 testes novos de operações**, incluídos nos 1.820, cobrem autorização, concorrência, convites, tenant, drift, histórico, agendas, relatórios, integração Workflow, recuperação e renderização HTML em processo isolado.
- Contas: **12 verificações em 37 comandos reais de CLI**, Python 3.13.5 / Debian 13 userland.
- Operações: **8 verificações em 23 comandos de CLI**, SQLite e **dois Agents em processos separados**, com assinaturas e evidências verificadas pelos contratos existentes. Python 3.12 / Debian 13 userland. As chamadas CLI desta aceitação são diretas ao entry point; a ponte local de subprocessos substitui SSH.
- As duas aceitações funcionais registraram exatamente o mesmo hash de runtime da versão final.

## Entregas

| Entrega | Implementação e limite |
|---|---|
| Cadastro com convite temporário | Uso único, hash, expiração, concorrência, autorização prévia à coleta e auditoria assinada. Convite local no Controller; provisionamento e confiança inicial SSH continuam administrativos. |
| Saúde da frota | Estado persistente, consulta por grupo/cliente, falha não renova coleta, worker sem sessão e suspensão. HTML estático; worker precisa ser agendado pelo operador. Não há portal público nem e-mail. |
| Mudanças inesperadas | Histórico conservado, revisão do ID mais recente e acesso administrativo. Escopo observado: distribuição, versão, kernel, fleet e três parâmetros de segurança; não monitora todos os arquivos. |
| Atualizações e reinício | APT somente leitura, catálogo ausente/antigo, origem security e flag de reinício. Não instala pacotes nem atualiza listas. Flag ausente no Debian permanece desconhecida; não é auditoria CVE. |
| Aplicação por grupos | Seleção explícita, tenant, pin, hash de aprovação, pausa e bloqueio de repetição/aplicação paralela. Reutiliza Workflow e broker existentes; teste de sistema/boot/transporte neste bloco usa fixtures. |
| Relatório mensal | UTC, isolamento, exportação privada e sem sobrescrita, escape HTML, JSON/HTML. Até 1000 registros por seção com aviso de truncamento; situação atual não é reconstrução do fim do mês. |
| Histórico e recuperação guiada | Workflow real com persistência/assinaturas reais: alteração só no piloto, recuperação preserva peer na fila e boot simulado é verificado. Sem reboot/SSH/broker root reais nesta rodada. Preserve workspace inteiro e backups remotos; não existe novo backup automático de produção. |

## Proteções preservadas

O novo código chama o Controller SSH e o Workflow existentes. Não reimplementa Ed25519, autorização do broker, proteção contra replay, assinatura de evidências ou rollback. Os arquivos de conexão e identidades são fixados por hash; alteração interrompe a operação para revisão.

Intenção de aplicação é persistida antes do envio. Timeout ou interrupção deixa revisão pendente; não há repetição automática de uma aplicação incerta. Outro plano não pode contornar a mesma pendência. Cancelamento é permitido somente antes de aplicação; restauração exige recuperação.

No teste de ligação com Workflow, foram usados os motores reais de transação persistente, arquivos temporários e assinaturas reais. Procfs, transporte e boot foram simulados. Após aplicar apenas no piloto, o fluxo pausou; a recuperação restaurou o piloto e conservou o peer na fila, sem aplicação. Isso não equivale a reboot real nem validação de aplicativos externos.

O banco de contas v1 é preservado por migração aditiva com metadata própria de operações. O teste de upgrade partiu de schema apenas de contas e conservou dados e login. O índice gerado STATE.json foi retirado do hash do runtime para que registrar um teste não altere a identidade do código; catálogos continuam cobertos.

## Skips conhecidos

Dois módulos de coleção da API de laboratório não executaram por falta de psycopg/fastapi. Esses skips podem representar vários testes não coletados. Um teste de procfs exigiu propriedade root indisponível neste ambiente. Os skips não foram ocultados nem as verificações enfraquecidas. São lacunas, não aprovação de integração API ou host.

## Usar e reproduzir

Consulte [o guia de operações](../../saas/OPERACOES.md). Há um [exemplo visual sintético do painel](../../saas/exemplos/painel.html), sem dados de cliente ou comprovação de máquina real.

```bash
python3 tools/saas_checks.py neighbors --output /tmp/guardian-saas-diretorio-novo
python3 guardian-test.py --full --output /tmp/guardian-full-diretorio-novo
/usr/bin/python3 lab/saas_cli_acceptance.py --output /tmp/guardian-contas.json
python3 lab/saas_operations_acceptance.py --output /tmp/guardian-operacoes.json
```

As aceitações exigem Debian 13 userland. Operações precisam do Python com dependências do Controller disponíveis. Não execute os laboratórios como instaladores na sua máquina.

## Próxima homologação

Em Debian 13 CLI com acesso administrativo e console: preparar duas máquinas/Agents, conferir pins, executar cadastro e coleta por SSH real, aplicar no piloto pelo broker root, conferir APIs/bancos por checks definidos pelo operador, reiniciar, verificar persistência, recuperar e conferir restauração após reboot. Só então avançar para Debian GUI. Portal SaaS público, cobrança automática, notificações externas e GUI interativa continuam fora desta entrega.
