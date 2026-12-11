# Verificar e distribuir uma versão

**VERSAO · Manutenção.** CI, pacote e atualização.

[Voltar às operações](README.md#operacoes)

```mermaid
flowchart TD
    N010["VERSAO-010 · Selecionar testes"]
    N010 --> N020
    N020["VERSAO-020 · Conferir resultados"]
    N020 -->|aprovado| N030
    N020 -->|corrigir e retestar| N010
    N030["VERSAO-030 · Preparar a distribuição"]
    N030 --> N040
    N040["VERSAO-040 · Verificar a atualização"]
```

## Etapas para consulta

Responsável pelo fluxo: **Manutenção**.

| Etapa | Quem atua | Entrada | Evidência ou saída | Próxima etapa |
|---|---|---|---|---|
| VERSAO-010 · Selecionar testes | Manutenção | Diferenças da revisão e contratos afetados | Bateria escolhida ou regressão completa | 020 |
| VERSAO-020 · Conferir resultados | Manutenção | Testes e verificações estruturais | Resultado e diagnóstico de falhas | aprovado → 030, corrigir e retestar → 010 |
| VERSAO-030 · Preparar a distribuição | Manutenção | Revisão validada e processo de pacote | Artefato e metadados de versão | 040 |
| VERSAO-040 · Verificar a atualização | Manutenção | Versão instalada, pacote e instruções de atualização | Versão e funcionamento conferidos após instalar | Fim |

## Implementação e roteiro

- [docs/CI-ENXUTO.md](../CI-ENXUTO.md)
- [hardening/UPDATE-USUARIO.md](../../hardening/UPDATE-USUARIO.md)
