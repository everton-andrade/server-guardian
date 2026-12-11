# Conferir detecção no convidado

**VIGILIA · Labs e Response.** Ensaio em Debian.

[Voltar às operações](README.md#operacoes)

```mermaid
flowchart TD
    N010["VIGILIA-010 · Registrar a referência"]
    N010 --> N020
    N020["VIGILIA-020 · Exercitar a detecção"]
    N020 --> N030
    N030["VIGILIA-030 · Conferir o serviço"]
```

## Etapas para consulta

Responsável pelo fluxo: **Labs e Response**.

| Etapa | Quem atua | Entrada | Evidência ou saída | Próxima etapa |
|---|---|---|---|---|
| VIGILIA-010 · Registrar a referência | Labs e Response | Convidado, fixture e acesso legítimo | Estado inicial da bancada | 020 |
| VIGILIA-020 · Exercitar a detecção | Labs e Response | Evento controlado no convidado | Observações do coletor e evidência do cenário | 030 |
| VIGILIA-030 · Conferir o serviço | Labs e Response | API, acesso autorizado e dados da referência | Resultado e decisão de continuidade | Fim |

## Implementação e roteiro

- [companies/labs/sectors/validation/vigilia/README.md](../../companies/labs/sectors/validation/vigilia/README.md)
