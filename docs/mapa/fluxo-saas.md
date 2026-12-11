# Administrar um cliente e sua frota

**SAAS · Platform.** Controller do cliente.

[Voltar às operações](README.md#operacoes)

```mermaid
flowchart TD
    N010["SAAS-010 · Autenticar o operador"]
    N010 --> N020
    N020["SAAS-020 · Selecionar a máquina"]
    N020 --> N030
    N030["SAAS-030 · Consultar as observações"]
    N030 -->|campanha solicitada| N040
    N040["SAAS-040 · Revisar a execução"]
```

## Etapas para consulta

Responsável pelo fluxo: **Platform**.

| Etapa | Quem atua | Entrada | Evidência ou saída | Próxima etapa |
|---|---|---|---|---|
| SAAS-010 · Autenticar o operador | Platform | Conta e organização | Sessão com papel definido | 020 |
| SAAS-020 · Selecionar a máquina | Platform | Convite e matrícula ou máquina existente | Alvo associado ao cliente | 030 |
| SAAS-030 · Consultar as observações | Platform | Escopo autorizado da sessão | Histórico e situação da máquina | campanha solicitada → 040 |
| SAAS-040 · Revisar a execução | Platform | Plano, limite do cliente e aprovações | Resultado do rollout e histórico | Fim |

## Implementação e roteiro

- [docs/saas/CLI.md](../saas/CLI.md)
- [docs/saas/OPERACOES.md](../saas/OPERACOES.md)
