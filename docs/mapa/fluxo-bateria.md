# Escolher a profundidade de validação

**BATERIA · Labs e Audit.** Regressão de software.

[Voltar às operações](README.md#operacoes)

```mermaid
flowchart TD
    N010["BATERIA-010 · Escolher a bateria"]
    N010 --> N020
    N020["BATERIA-020 · Executar os testes"]
    N020 --> N030
    N030["BATERIA-030 · Revisar o resumo"]
```

## Etapas para consulta

Responsável pelo fluxo: **Labs e Audit**.

| Etapa | Quem atua | Entrada | Evidência ou saída | Próxima etapa |
|---|---|---|---|---|
| BATERIA-010 · Escolher a bateria | Labs e Audit | Alteração e abrangência desejada | Seleção quick, blocks ou intense | 020 |
| BATERIA-020 · Executar os testes | Labs e Audit | Ambiente de desenvolvimento preparado | Logs e resultados por conjunto | 030 |
| BATERIA-030 · Revisar o resumo | Labs e Audit | Contagens, falhas e testes ignorados | tiers.json e decisão sobre ensaio nativo LAB | Fim |

## Implementação e roteiro

- [docs/lab/BATERIAS-E-REBOOT.md](../lab/BATERIAS-E-REBOOT.md)
- [guardian-verify.py](../../guardian-verify.py)
