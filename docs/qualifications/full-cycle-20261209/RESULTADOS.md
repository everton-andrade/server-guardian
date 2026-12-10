# Testes completos disponíveis — 09/12/2026

**A suíte disponível passou. O ciclo SaaS remoto completo continua pendente de implementação e homologação.** Não foi declarado aprovado um fluxo ainda inexistente.

- Regressão: **1.787 passaram, 0 falharam, 3 skips**, em 23,864 s no executor (Python 3.12 do ambiente de testes).
- Aceitação funcional: **12 verificações, 37 comandos reais**, Python 3.13.5 no userland Debian 13.
- A aceitação exercitou duas organizações, bloqueio de acesso entre clientes, permissões, revogação, proteção do último administrador, limitação de login, auditoria e snapshot/restauração SQLite. Os estados eram sintéticos e descartáveis.
- Nenhuma VM foi criada/iniciada; não houve hardening do host, reboot ou teste GUI. Não houve publicação no GitHub.

## Grupos relevantes dentro da regressão

As contagens abaixo são subconjuntos dos 1.787 testes, não execuções adicionais nem comprovação de integração entre todos os componentes.

| Área | Testes locais aprovados |
|---|---:|
| `tests.saas.` | 36 |
| `tests.test_group_rollback` | 4 |
| `tests.test_persistent_sysctl` | 21 |
| `tests.test_p2_signed_policy` | 15 |
| `tests.test_p2_execution_receipts` | 12 |
| `tests.test_execution_campaign` | 19 |
| `tests.test_control_entitlement` | 1 |
| `tests.test_control_migration` | 9 |

## Situação do bloco proposto

| Área | Resultado e limite |
|---|---|
| Cadastro de máquinas | Cadastro SSH existente exige provisionamento e confiança prévios; convites temporários e vínculo SaaS não implementados. |
| Comunicação autenticada | Testes locais de assinatura e replay; transporte remoto SaaS e presença do Agent não homologados neste bloco. |
| Planos e limites | Gate comercial existente passou em teste isolado; mensalidade, expiração e retorno gratuito não integrados ao SaaS. |
| Execução autorizada | Campanhas, seleção e isolamento de grupos testados com simulações locais; sem execução remota associada à sessão SaaS. |
| Reconexão e duplicidade | Timeout, replay e retomada de rollback locais passaram; reconexão de dois Agents por rede ainda não homologada. |
| Relatórios | Exportadores existentes cobertos pela suíte; relatório único do ciclo SaaS remoto ainda depende da integração. |
| Instalação guiada | Guias existentes; novo fluxo único Controller–Agent com convites e planos ainda não disponível. |
| Persistência e rollback | Boot IDs e operações de sistema simulados; nenhum reboot ou alteração de hardening real executado nesta rodada. |

## Skips e lacunas

1. A coleção de `lab/reference_api/tests/test_api.py` foi ignorada porque falta psycopg. A integração usa PostgreSQL descartável e não deve ser substituída por SQLite para parecer aprovada.
2. A coleção de `lab/reference_api/tests/test_security_inputs.py` foi ignorada porque falta fastapi. Esses dois skips de coleção representam módulos inteiros, não necessariamente só dois testes individuais. A API sintética é um laboratório separado do SaaS.
3. `test_real_procfs_value_is_bounded` foi ignorado porque fs.protected_hardlinks não satisfaz a exigência de propriedade root no ambiente. A verificação não foi enfraquecida.

Persistência de configuração e mudança de boot foram testadas localmente com valores/boot IDs simulados. Isso não é reboot de duas máquinas. A aceitação CLI usou processos separados e banco real em arquivos, mas não criou dois Agents nem conectou máquinas por rede.

## O que falta para a aceitação ponta a ponta

Integrar máquinas a organizações, convite/aprovação, plano com limite e vencimento, presença do Agent, execução vinculada às permissões SaaS e acompanhamento de tarefas. Depois, validar dois Agents independentes: aplicar em apenas um, provar o isolamento de clientes e grupos, reiniciar, verificar persistência e restaurar sem atingir o outro. Reutilizar broker, assinaturas e mecanismos de rollback existentes.

## Reproduzir os testes executados

Na raiz, com as dependências de desenvolvimento instaladas:

```bash
python3 guardian-test.py --full --output /tmp/guardian-regressao-diretorio-novo
/usr/bin/python3 lab/saas_cli_acceptance.py --output /tmp/guardian-saas-cli-novo.json
```

O segundo comando exige userland Debian 13. A suíte precisa de pytest e dependências próprias; veja os logs e o JUnit para identificar skips. `resultado.json` contém a matriz para automação. Os hashes a seguir verificam os arquivos locais, sem constituir atestado independente.
