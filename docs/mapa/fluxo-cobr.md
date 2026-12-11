# Simular cobrança e emissão fiscal

**COBR · Commerce com Platform.** Simulação local; emissão real bloqueada.

[Voltar às operações](README.md#operacoes)

```mermaid
flowchart TD
    N010["COBR-010 · Registrar o contrato"]
    N010 --> N020
    N020["COBR-020 · Reconciliar o pagamento"]
    N020 --> N030
    N030["COBR-030 · Registrar o documento"]
    N030 --> N040
    N040["COBR-040 · Verificar o encerramento"]
```

## Etapas para consulta

Responsável pelo fluxo: **Commerce com Platform**.

| Etapa | Quem atua | Entrada | Evidência ou saída | Próxima etapa |
|---|---|---|---|---|
| COBR-010 · Registrar o contrato | Commerce com Platform | Organização, limite e valor em centavos | Mensalidade fictícia | 020 |
| COBR-020 · Reconciliar o pagamento | Commerce com Platform | Evento do provedor simulado | Pagamento reconhecido pelo worker | 030 |
| COBR-030 · Registrar o documento | Commerce com Platform | Pagamento confirmado em simulação | Registro fiscal simulado | 040 |
| COBR-040 · Verificar o encerramento | Commerce com Platform | Cancelamento de renovação e vencimento | Retorno ao plano gratuito na demonstração | Fim |

## Implementação e roteiro

- [docs/saas/COBRANCA-E-REPLICAS.md](../saas/COBRANCA-E-REPLICAS.md)
