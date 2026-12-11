# Revisar um alerta do sensor

**EVENTO · Platform.** Sensor e central de eventos.

[Voltar às operações](README.md#operacoes)

```mermaid
flowchart TD
    N010["EVENTO-010 · Selecionar a fonte"]
    N010 --> N020
    N020["EVENTO-020 · Consultar os eventos"]
    N020 --> N030
    N030["EVENTO-030 · Revisar a observação"]
```

## Etapas para consulta

Responsável pelo fluxo: **Platform**.

| Etapa | Quem atua | Entrada | Evidência ou saída | Próxima etapa |
|---|---|---|---|---|
| EVENTO-010 · Selecionar a fonte | Platform | Eventos locais ou coleta autenticada | Origem identificada | 020 |
| EVENTO-020 · Consultar os eventos | Platform | Janela de consulta e política do sensor | Registros e alertas disponíveis | 030 |
| EVENTO-030 · Revisar a observação | Platform | Histórico da máquina | Exportação para análise ou triagem RESP | Fim |

## Implementação e roteiro

- [docs/CENTRAL-DE-EVENTOS-CLI.md](../CENTRAL-DE-EVENTOS-CLI.md)
- [guardian-eventos.py](../../guardian-eventos.py)
