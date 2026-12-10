# Roteiro local Debian 13 — referência SecurityX

## Referência escolhida e limite

CompTIA SecurityX V5, exame CAS-005, é a referência avançada de segurança escolhida para este roteiro, junto aos fundamentos de Security+. A página oficial foi consultada em 10/12/2026: https://www.comptia.org/en-us/certifications/securityx/ .

CompTIA oferece certificações profissionais, não uma norma de configuração Debian ou um selo obtido executando shell. O roteiro é uma organização temática própria pelos quatro domínios (governança/risco/conformidade, arquitetura, engenharia e operações), não transcrição integral dos objetivos, preparação completa de exame ou implementação de todos os seus temas. Não existe resultado “CompTIA total”, certificado automático ou percentual de conformidade neste programa.

Para configuração técnica específica de um SO, um benchmark aplicável, como CIS, precisa de versão, perfil e avaliação próprios. Este roteiro não se apresenta como CIS, STIG ou ISO.

## Executar sem alterar o sistema

Na pasta do projeto, use o Python do ambiente de instalação:

```bash
GUARDIAN_PYTHON=.venv/bin/python bash guardian-security.sh
```

Se ainda não houver ambiente:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install ./sg-module00-controller-agent-v0.1
GUARDIAN_PYTHON=.venv/bin/python bash guardian-security.sh
```

A instalação de dependências é uma etapa explícita, fora do script. Não utiliza API de IA, Daybreak, conta de auditoria ou serviço pago. O script de auditoria não baixa ferramentas, atualiza APT, instala pacotes, configura o host ou executa scans de nuvem. Processamento e arquivos locais ainda consomem recursos do computador; não é promessa de saldo ilimitado de chat ou crédito em outro produto.

Sem argumentos, o launcher informa que criará uma pasta privada com data/identificador dentro do HOME. Para escolher a pasta:

```bash
.venv/bin/python guardian-security.py audit --output "$HOME/guardian-seguranca/avaliacao-001"
```

A pasta precisa ser nova e ficar fora do código. Ela contém:

- `relatorio.html`: leitura humana e próximos passos;
- `ROTEIRO.md`: observações e checklist com as evidências humanas necessárias;
- `resultado.json`: resultado estruturado, referência e limitações;
- `LEIA-ME.txt`: orientação inicial.

Não há envio automático. O relatório é privado e não deve ser publicado como se fosse evidência pública anonimizada. O diagnóstico não pede senha de sudo; comandos sem permissão são tratados como indisponíveis. Algumas verificações só podem ser completadas com privilégios/ambiente adequados, mas não marcar ausência de acesso como proteção ativa.

## Verificações técnicas

O relatório inclui 20 verificações locais no catálogo atual: Debian/versão, cache de atualizações, atualização automática, reinício pendente, configuração SSH, contas/privilégios, listeners segundo política, metadados críticos, logs, cinco controles sysctl existentes, nftables, AppArmor, sincronização de tempo e observação da camada crypt do dispositivo raiz.

Reutilizamos os coletores e validadores existentes para atualizações, listeners, SSH e integridade. O catálogo aprovado continua sendo a origem dos cinco controles de kernel. Não foi reimplementado broker, Ed25519, replay, identidade, assinatura ou rollback.

Estados:

| Estado | Interpretação |
|---|---|
| `ok_observed` | O valor observado atende ao critério local; não é certificação ou prova de persistência |
| `attention` | Requer análise/correção aprovada |
| `unknown` | Evidência incompleta, ferramenta/permissão ausente ou contexto não verificado |
| `manual_required` | Depende de política, contexto ou evidência humana |
| `unsupported` | SO fora do Debian 13 previsto neste roteiro |

Regras presentes não provam eficácia de firewall. AppArmor presente não prova confinamento da aplicação. Um dispositivo crypt não comprova recuperação de chave ou proteção de todos os volumes. Cache APT local não é scanner CVE. Histórico de logs não comprova novo reboot. Ausência da flag `reboot-required` no Debian não prova dispensa de reinício. Container não equivale a VM nativa, e um runner Ubuntu não homologa o Debian do cliente.

Para SSH com regras Match, forneça o contexto real previamente revisado:

```bash
.venv/bin/python guardian-security.py audit --ssh-context /CAMINHO/PRIVADO/contexto.json --policy /CAMINHO/PRIVADO/politica.json --output "$HOME/guardian-seguranca/avaliacao-002"
```

São os contratos já existentes (`sg00.access_diagnostics.validate_context` e `sg.machine-diagnostic-policy.v1`), não novos formatos livres de configuração. Consulte os guias de diagnóstico do projeto. O contexto não comprova que a sessão de emergência ou o sudo do operador funcionem.

## 24 itens humanos obrigatórios no roteiro

O programa não marca automaticamente esses itens como aprovados. Eles cobrem responsáveis/inventário, risco/exceções, políticas/obrigações, treinamento, terceiros/mudanças, continuidade/métricas, fluxos/segmentação, IAM/MFA, criptografia/chaves, DNSSEC, nuvem/terceiros, acesso físico/boot, contratos da aplicação, configuração por papel, cadeia de software, isolamento, acesso administrativo alternativo, criptografia de disco, restauração de backup, persistência/rollback, detecção, incidentes, vulnerabilidades e revisão operacional.

Para cada um: documente responsável, data, escopo, resultado e evidência. O texto do relatório explica o que conferir. Não basta marcar uma caixa ou anexar uma declaração sem exercício correspondente.

## Alterações controladas e recuperação

O modo `operacao` delega integralmente ao `guardian-ops.py` existente. Ele pode contatar somente os alvos do grupo explicitamente configurado e usar suas identidades/pins; o diagnóstico simples não inicia essa operação. É necessária instalação/enrollment e um grupo com verificações de saúde já preparado. Não inventar pins ou usar um alvo arbitrário para forçar aplicação.

```bash
# Preparar o workspace a partir do grupo próprio já revisado:
.venv/bin/python guardian-security.py operacao --state "$HOME/guardian-operacao" iniciar /CAMINHO/PRIVADO/grupo.json
.venv/bin/python guardian-security.py operacao --state "$HOME/guardian-operacao" cadastrar

# Auditar a aplicação e criar plano atual, sem aplicar:
.venv/bin/python guardian-security.py operacao --state "$HOME/guardian-operacao" auditar
.venv/bin/python guardian-security.py operacao --state "$HOME/guardian-operacao" planejar SG-03-KPTR

# Somente após revisar o plano e sua aprovação exata:
.venv/bin/python guardian-security.py operacao --state "$HOME/guardian-operacao" aplicar --approve HASH_DO_PLANO
.venv/bin/python guardian-security.py operacao --state "$HOME/guardian-operacao" verificar
.venv/bin/python guardian-security.py operacao --state "$HOME/guardian-operacao" relatorio

# Se for necessário restaurar a mudança registrada:
.venv/bin/python guardian-security.py operacao --state "$HOME/guardian-operacao" recuperar --confirm
```

Os IDs existentes são SG-03-KPTR, SG-03-DMESG, SG-03-HARDLINKS, SG-03-FIFOS e SG-03-SUID-DUMPS. A aplicabilidade/edição/plano e as autorizações continuam no fluxo original. Não reduzir proteção existente apenas para igualar um valor esperado.

Os comandos acima são um roteiro, não uma sequência que o audit execute automaticamente. Faça uma mudança aprovada por vez ou lote previsto no protocolo. Reboot exige autorização própria, janela e acesso alternativo. Execute-o pelo acesso administrativo autorizado e repita verificar e os testes de aplicação. Um status pendente não é conclusão.

Não há novos controles automáticos para SSH, PAM/senhas, firewall, criptografia de disco, pacotes ou DNSSEC neste bloco. Essas mudanças dependem de contexto e implementação/testes específicos. A configuração DNSSEC homologada deve ser mantida, com validação real e recuperação; não redefinir resolv.conf ou serviços para satisfazer um checklist.

## Evidências e entrega

O resultado local JSON é um relatório de observação, não recibo assinado de Agent. Os recibos, planos, proteção contra replay e recuperação do fluxo de operação permanecem os existentes. Testar unitariamente o launcher não equivale a homologar hardening/reboot em Debian nativo.

O CI permanece enxuto. Nenhum scan Daybreak foi iniciado, e nenhum crédito de scan ou API de IA foi utilizado por este roteiro. O estado de assinatura e franquia dessas ferramentas precisa ser consultado em seus serviços; o script não presume saldo ou restaura crédito.
