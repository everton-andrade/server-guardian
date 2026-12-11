# Ensaiar falhas de periféricos

**HW · Labs.** Dispositivos virtuais no Debian CLI.

[Voltar às operações](README.md#operacoes)

```mermaid
flowchart TD
    N010["HW-010 · Preparar dispositivos de teste"]
    N010 --> N020
    N020["HW-020 · Executar o cenário"]
    N020 --> N030
    N030["HW-030 · Conferir a recuperação"]
```

## Etapas para consulta

Responsável pelo fluxo: **Labs**.

| Etapa | Quem atua | Entrada | Evidência ou saída | Próxima etapa |
|---|---|---|---|---|
| HW-010 · Preparar dispositivos de teste | Labs | VM com interface de gestão separada | Inventário inicial dos dispositivos | 020 |
| HW-020 · Executar o cenário | Labs | Periférico virtual selecionado | Falha observada e efeito no convidado | 030 |
| HW-030 · Conferir a recuperação | Labs | Retorno do dispositivo e sondas de acesso | Relatórios HTML e JSON | Fim |

## Implementação e roteiro

- [companies/labs/sectors/validation/hardware/README.md](../../companies/labs/sectors/validation/hardware/README.md)
