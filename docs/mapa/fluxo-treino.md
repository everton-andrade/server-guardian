# Realizar um treinamento

**TREINO · Platform.** Piloto com caixas locais.

[Voltar às operações](README.md#operacoes)

```mermaid
flowchart TD
    N010["TREINO-010 · Preparar o exercício"]
    N010 --> N020
    N020["TREINO-020 · Aprovar o agendamento"]
    N020 --> N030
    N030["TREINO-030 · Entregar o exercício"]
    N030 --> N040
    N040["TREINO-040 · Registrar relato e reforço"]
```

## Etapas para consulta

Responsável pelo fluxo: **Platform**.

| Etapa | Quem atua | Entrada | Evidência ou saída | Próxima etapa |
|---|---|---|---|---|
| TREINO-010 · Preparar o exercício | Platform | Grupo e mensagem educativa | Prévia do público e do conteúdo | 020 |
| TREINO-020 · Aprovar o agendamento | Gestor | Revisão pelo gestor | Campanha autorizada | 030 |
| TREINO-030 · Entregar o exercício | Platform | Caixas de teste dos participantes | Atividade disponível | 040 |
| TREINO-040 · Registrar relato e reforço | Participante e gestor | Participação na atividade | Relato para atendimento e relatório do gestor | Fim |

## Implementação e roteiro

- [docs/saas/TREINAMENTO.md](../saas/TREINAMENTO.md)
- [guardian-training-demo.py](../../guardian-training-demo.py)
