# Executar uma operação privilegiada autorizada

**BROKER · Platform.** Controller, Agent e broker.

[Voltar às operações](README.md#operacoes)

```mermaid
flowchart TD
    N010["BROKER-010 · Preparar a solicitação"]
    N010 --> N020
    N020["BROKER-020 · Encaminhar ao broker"]
    N020 --> N030
    N030["BROKER-030 · Verificar autorização"]
    N030 -->|autorizado| N040
    N030 -->|recusado| N050
    N040["BROKER-040 · Executar o controle"]
    N040 --> N050
    N050["BROKER-050 · Conferir a evidência"]
```

## Etapas para consulta

Responsável pelo fluxo: **Platform**.

| Etapa | Quem atua | Entrada | Evidência ou saída | Próxima etapa |
|---|---|---|---|---|
| BROKER-010 · Preparar a solicitação | Controller | Identidades vinculadas e operação prevista | Pedido assinado pelo Controller | 020 |
| BROKER-020 · Encaminhar ao broker | Agent | Agent conhecido pelo canal SSH | Pedido entregue para validação | 030 |
| BROKER-030 · Verificar autorização | Broker | Assinatura, identidade, operação e proteção contra replay | Pedido autorizado ou recusado | autorizado → 040, recusado → 050 |
| BROKER-040 · Executar o controle | Broker | Estado esperado e operação autorizada | Resultado da consulta, aplicação ou rollback | 050 |
| BROKER-050 · Conferir a evidência | Controller | Resposta ou falha de autorização | Recibo verificável quando emitido ou motivo de recusa | Fim |

## Implementação e roteiro

- [hardening/OPERACAO.md](../../hardening/OPERACAO.md)
- [docs/PRIMEIRO-CICLO-FROTA.md](../PRIMEIRO-CICLO-FROTA.md)
