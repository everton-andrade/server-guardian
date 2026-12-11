# Migrar a versão de um controle

**MIG · Platform.** Migração revisada.

[Voltar às operações](README.md#operacoes)

```mermaid
flowchart TD
    N010["MIG-010 · Identificar a versão instalada"]
    N010 --> N020
    N020["MIG-020 · Revisar a transição"]
    N020 -->|aceita| N030
    N030["MIG-030 · Conferir o resultado"]
```

## Etapas para consulta

Responsável pelo fluxo: **Platform**.

| Etapa | Quem atua | Entrada | Evidência ou saída | Próxima etapa |
|---|---|---|---|---|
| MIG-010 · Identificar a versão instalada | Platform | Catálogo e estado da operação | Versões e requisitos da migração | 020 |
| MIG-020 · Revisar a transição | Platform | Estado verificado e plano | Decisão de prosseguir ou interromper | aceita → 030 |
| MIG-030 · Conferir o resultado | Platform | Execução da migração suportada | Registros e conferência do estado final | Fim |

## Implementação e roteiro

- [docs/MIGRACAO-CONTROLES.md](../MIGRACAO-CONTROLES.md)
- [guardian-migrate.py](../../guardian-migrate.py)
