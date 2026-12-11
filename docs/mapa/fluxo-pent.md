# Comparar cenários defensivos

**PENT · Pentest com Labs.** Ensaios locais em bancada.

[Voltar às operações](README.md#operacoes)

```mermaid
flowchart TD
    N010["PENT-010 · Selecionar cenário"]
    N010 --> N020
    N020["PENT-020 · Medir antes da mudança"]
    N020 --> N030
    N030["PENT-030 · Repetir com o perfil ativo"]
    N030 --> N040
    N040["PENT-040 · Repetir após restauração"]
```

## Etapas para consulta

Responsável pelo fluxo: **Pentest com Labs**.

| Etapa | Quem atua | Entrada | Evidência ou saída | Próxima etapa |
|---|---|---|---|---|
| PENT-010 · Selecionar cenário | Pentest com Labs | Catálogo e papel do convidado | Objetivo e critério observável | 020 |
| PENT-020 · Medir antes da mudança | Pentest com Labs | VM e aplicação de referência | Achado, aprovação ou medição inconclusiva | 030 |
| PENT-030 · Repetir com o perfil ativo | Pentest com Labs | Mesmo cenário após hardening | Resultado por ID e integridade da API | 040 |
| PENT-040 · Repetir após restauração | Pentest com Labs | Estado recuperado pelo Labs | Comparação das três fases | Fim |

## Implementação e roteiro

- [companies/pentest/README.md](../../companies/pentest/README.md)
- [companies/labs/sectors/validation/referencias/README.md](../../companies/labs/sectors/validation/referencias/README.md)
