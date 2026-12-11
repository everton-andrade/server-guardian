# Executar uma campanha de hardening

**HARD · Platform.** Controles assinados do catálogo.

[Voltar às operações](README.md#operacoes)

```mermaid
flowchart TD
    N010["HARD-010 · Selecionar grupo e modo"]
    N010 --> N020
    N020["HARD-020 · Preparar a unidade"]
    N020 --> N030
    N030["HARD-030 · Aprovar o plano"]
    N030 -->|aprovado| N040
    N030 -->|aguarda revisão| N030
    N040["HARD-040 · Executar a unidade"]
    N040 -->|aplicado| N050
    N040 -->|ignorado| N070
    N040 -->|falha após mudança| N080
    N040 -->|inconclusivo| N090
    N050["HARD-050 · Conferir a aplicação"]
    N050 -->|pendente_reboot| N060
    N050 -->|verificado| N070
    N050 -->|falha| N080
    N060["HARD-060 · Verificar persistência"]
    N060 -->|verificado| N070
    N060 -->|estado desconhecido| N090
    N070["HARD-070 · Reconciliar resultados"]
    N070 -->|outra unidade| N020
    N070 -->|nova aprovação| N030
    N070 -->|unidades encerradas| N100
    N080["HARD-080 · Verificar recuperação"]
    N080 -->|requer reboot| N060
    N080 -->|confirmado| N070
    N080 -->|inconclusivo| N090
    N090["HARD-090 · Interromper a campanha"]
    N100["HARD-100 · Registrar o encerramento"]
```

## Etapas para consulta

Responsável pelo fluxo: **Platform**.

| Etapa | Quem atua | Entrada | Evidência ou saída | Próxima etapa |
|---|---|---|---|---|
| HARD-010 · Selecionar grupo e modo | Platform | Registro de máquinas e controles | Campanha em a_preparar | 020 |
| HARD-020 · Preparar a unidade | Platform | Grupo, blocos e dependências | Planos e hash de aprovação; recusas identificadas | 030 |
| HARD-030 · Aprovar o plano | Operador | Estado aguardando_aprovacao | Hash conferido antes de liberar a unidade | aprovado → 040, aguarda revisão → 030 |
| HARD-040 · Executar a unidade | Controller, Agent e broker | Plano e configuração conferidos | Intenção registrada e resultados por controle | aplicado → 050, ignorado → 070, falha após mudança → 080, inconclusivo → 090 |
| HARD-050 · Conferir a aplicação | Platform | Verificações de saúde do grupo | Resultado de saúde e de aplicação | pendente_reboot → 060, verificado → 070, falha → 080 |
| HARD-060 · Verificar persistência | Operador e Controller | Reboot autorizado e recibos | Resultado de verificar | verificado → 070, estado desconhecido → 090 |
| HARD-070 · Reconciliar resultados | Platform | Resultados das máquinas e unidades | Estado concluido, parcial ou próxima unidade | outra unidade → 020, nova aprovação → 030, unidades encerradas → 100 |
| HARD-080 · Verificar recuperação | Platform | Rollback e saúde da aplicação | Resultado revertido ou recuperação pendente | requer reboot → 060, confirmado → 070, inconclusivo → 090 |
| HARD-090 · Interromper a campanha | Platform | Estado interrompido | Journal para revisão administrativa | Fim |
| HARD-100 · Registrar o encerramento | Platform | Unidades reconciliadas | Relatório e estado concluido, concluido_parcialmente ou recuperado | Fim |

## Implementação e roteiro

- [docs/MODOS-DE-EXECUCAO.md](../MODOS-DE-EXECUCAO.md)
- [companies/platform/sectors/control_plane/tools/execution_campaign.py](../../companies/platform/sectors/control_plane/tools/execution_campaign.py)
