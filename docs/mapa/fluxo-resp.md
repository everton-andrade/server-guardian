# Atender um incidente

**RESP · Response com Platform.** Triagem autorizada no Controller.

[Voltar às operações](README.md#operacoes)

```mermaid
flowchart TD
    N010["RESP-010 · Conferir autorização"]
    N010 --> N020
    N020["RESP-020 · Abrir o caso"]
    N020 --> N030
    N030["RESP-030 · Coletar a observação"]
    N030 -->|coleta concluída| N040
    N030 -->|sessão encerrada| N050
    N030 -->|recusada ou inconclusiva| N060
    N040["RESP-040 · Revisar alertas"]
    N040 -->|nova coleta| N030
    N040 -->|encerrar| N070
    N050["RESP-050 · Renovar a sessão"]
    N050 --> N040
    N060["RESP-060 · Revisar a pendência"]
    N070["RESP-070 · Encerrar o caso"]
```

## Etapas para consulta

Responsável pelo fluxo: **Response com Platform**.

| Etapa | Quem atua | Entrada | Evidência ou saída | Próxima etapa |
|---|---|---|---|---|
| RESP-010 · Conferir autorização | Equipe Response | Operador, organização, máquina, chamado e prazo | Escopo confirmado pela equipe | 020 |
| RESP-020 · Abrir o caso | Response com Platform | Sessão válida e autorização do cliente | Identificador do caso | 030 |
| RESP-030 · Coletar a observação | Response e Agent | Caso aberto e autorização vigente | Tentativa registrada e referência à observação | coleta concluída → 040, sessão encerrada → 050, recusada ou inconclusiva → 060 |
| RESP-040 · Revisar alertas | Response com Platform | Histórico da máquina e observação | Nota de triagem ou de atendimento | nova coleta → 030, encerrar → 070 |
| RESP-050 · Renovar a sessão | Operador | Credencial do operador ainda autorizado | Nova consulta ao caso | 040 |
| RESP-060 · Revisar a pendência | Response com Platform | Prazo, vínculo ou tentativa sem desfecho | Decisão registrada pela equipe | Fim |
| RESP-070 · Encerrar o caso | Response com Platform | Resultado verificado com o cliente | Registro de encerramento e bloqueio de novas coletas | Fim |

## Implementação e roteiro

- [companies/response/README.md](../../companies/response/README.md)
- [tests/response/retomada.py](../../tests/response/retomada.py)
