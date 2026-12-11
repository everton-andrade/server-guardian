# Preparar réplica de cliente

**REPLICA · Labs.** Debian 13 amd64, preparação local.

[Voltar às operações](README.md#operacoes)

```mermaid
flowchart TD
    N010["REPLICA-010 · Revisar o perfil"]
    N010 --> N020
    N020["REPLICA-020 · Conferir a imagem base"]
    N020 -->|aceita| N030
    N030["REPLICA-030 · Preparar a réplica"]
    N030 --> N040
    N040["REPLICA-040 · Validar o convidado"]
```

## Etapas para consulta

Responsável pelo fluxo: **Labs**.

| Etapa | Quem atua | Entrada | Evidência ou saída | Próxima etapa |
|---|---|---|---|---|
| REPLICA-010 · Revisar o perfil | Labs | Metadados de sistema, pacotes e serviços | Lista explicitamente aprovada | 020 |
| REPLICA-020 · Conferir a imagem base | Labs | Imagem limpa e SHA256 esperado | Base aceita ou preparação recusada | aceita → 030 |
| REPLICA-030 · Preparar a réplica | Labs | Base aprovada e diretório novo | Overlay, seed e manifesto da réplica | 040 |
| REPLICA-040 · Validar o convidado | Operador do Labs | Inicialização separada no Labs | Resultado de boot e serviços a verificar na VM | Fim |

## Implementação e roteiro

- [docs/saas/COBRANCA-E-REPLICAS.md](../saas/COBRANCA-E-REPLICAS.md)
- [companies/labs/sectors/replicas](../../companies/labs/sectors/replicas)
