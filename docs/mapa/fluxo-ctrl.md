# Contribuir com um controle

**CTRL · Platform com Labs e Audit.** Catálogo versionado.

[Voltar às operações](README.md#operacoes)

```mermaid
flowchart TD
    N010["CTRL-010 · Declarar o controle"]
    N010 --> N020
    N020["CTRL-020 · Validar o contrato"]
    N020 -->|aceito| N030
    N030["CTRL-030 · Ensaiar o controle"]
    N030 --> N040
    N040["CTRL-040 · Registrar a homologação"]
```

## Etapas para consulta

Responsável pelo fluxo: **Platform com Labs e Audit**.

| Etapa | Quem atua | Entrada | Evidência ou saída | Próxima etapa |
|---|---|---|---|---|
| CTRL-010 · Declarar o controle | Platform com Labs e Audit | Objetivo, impacto e valor esperado | Definição para revisão | 020 |
| CTRL-020 · Validar o contrato | Platform com Labs e Audit | Definição e catálogo atual | Compatibilidade e conflitos avaliados | aceito → 030 |
| CTRL-030 · Ensaiar o controle | Platform com Labs e Audit | VM e acesso alternativo | Aplicação, persistência e recuperação verificadas | 040 |
| CTRL-040 · Registrar a homologação | Platform com Labs e Audit | Evidências do ensaio | Resultado vinculado à versão do controle | Fim |

## Implementação e roteiro

- [controls/CONTRIBUTING.md](../../controls/CONTRIBUTING.md)
- [hardening/CONTRIBUICOES.md](../../hardening/CONTRIBUICOES.md)
