# Avaliar postura e evidências

**AUDIT · Audit com Platform.** Diagnóstico e seleção de perfis.

[Voltar às operações](README.md#operacoes)

```mermaid
flowchart TD
    N010["AUDIT-010 · Escolher os critérios"]
    N010 --> N020
    N020["AUDIT-020 · Coletar observações"]
    N020 --> N030
    N030["AUDIT-030 · Avaliar as evidências"]
    N030 --> N040
    N040["AUDIT-040 · Emitir o relatório"]
```

## Etapas para consulta

Responsável pelo fluxo: **Audit com Platform**.

| Etapa | Quem atua | Entrada | Evidência ou saída | Próxima etapa |
|---|---|---|---|---|
| AUDIT-010 · Escolher os critérios | Audit com Platform | Sistema, perfil e prioridade do cliente | Escopo e conflitos identificados | 020 |
| AUDIT-020 · Coletar observações | Audit com Platform | Estado acessível do sistema | Achados, restrições de leitura e cobertura | 030 |
| AUDIT-030 · Avaliar as evidências | Audit com Platform | Observações, critérios e recibos quando disponíveis | Controles avaliados e lacunas de evidência | 040 |
| AUDIT-040 · Emitir o relatório | Audit com Platform | Resultados da avaliação | Relatório para revisão e seleção de controles | Fim |

## Implementação e roteiro

- [docs/security/EXECUTAR-PERFIS.md](../security/EXECUTAR-PERFIS.md)
- [docs/security/PERFIS-E-CONFLITOS.md](../security/PERFIS-E-CONFLITOS.md)
- [docs/saas/DIAGNOSTICO.md](../saas/DIAGNOSTICO.md)
