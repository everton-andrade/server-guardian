# SG08-C02 — Solicitação de integração ao responsável pelo Módulo 00

**Não altera o Módulo 00 e não autoriza operações privilegiadas.**

## Ponto de integração recomendado

O Controller deve consultar o SG08 **antes de criar** uma nova transação de
hardening. Os resultados `ready_for_planning` ou `eligible` nunca substituem
a autorização operacional, a validação de identidade, a assinatura da operação
ou a política do broker. A decisão comercial precisa ser aplicada no ponto
real de criação de operações, não somente na CLI de preflight.

O responsável pelo Módulo 00 deve identificar e revisar esse ponto de criação
antes de qualquer patch. Não inserir verificações de licença no broker, na
fase `apply`, na fase `verify` ou no mecanismo de recuperação.

## Matriz de aceitação

| Contexto | Requisito |
|---|---|
| Nova operação, licença inválida/ausente/expirada/revogada | Não criar transação |
| Nova operação, licença elegível, autorização operacional negada | Não criar transação |
| Nova operação, ambas as decisões favoráveis | Seguir para autorização operacional independente |
| Transação já autenticada e iniciada, licença expira | Prosseguir sem revalidar licença |
| Rollback/recovery/diagnóstico, licença inválida | Permitir fluxo operacional de recuperação |
| Evidência existente e exportação, licença inválida | Preservar acesso de leitura |
| Interface comercial indisponível | Falhar fechado **somente para novas operações licenciadas** |

## Evidência exigida antes de declarar SG08_C02=PASS

- Patch do Módulo 00 revisado e aprovado pelo responsável por esse módulo.
- Testes com Controller real, Agent, broker e diário transacional persistente.
- Testes de falha entre autorização, `prepare`, `apply` e `recover`.
- Controle de concorrência na criação de operações licenciadas.
- Confirmação de que dados fornecidos pelo cliente não substituem identidades autenticadas.
- Testes de rollback com licença ausente, inválida, expirada e revogada.

As 239 aprovações locais informadas pelo proprietário validam a suíte atual,
mas **não** provam a integração efetiva do bloqueio ao ponto de execução.
