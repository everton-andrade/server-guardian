# Verificar uma licença

**LIC · Commerce.** Verificação SG08.

[Voltar às operações](README.md#operacoes)

```mermaid
flowchart TD
    N010["LIC-010 · Receber o documento"]
    N010 --> N020
    N020["LIC-020 · Verificar validade"]
    N020 --> N030
    N030["LIC-030 · Apresentar a situação"]
```

## Etapas para consulta

Responsável pelo fluxo: **Commerce**.

| Etapa | Quem atua | Entrada | Evidência ou saída | Próxima etapa |
|---|---|---|---|---|
| LIC-010 · Receber o documento | Commerce | Licença e material de verificação previsto no contrato | Entrada para validação | 020 |
| LIC-020 · Verificar validade | Commerce | Documento recebido e regras SG08 | Resultado de licença válido ou inválido | 030 |
| LIC-030 · Apresentar a situação | Commerce | Resultado do verificador | Situação apresentada ao consumidor da API | Fim |

## Implementação e roteiro

- [companies/commerce/README.md](../../companies/commerce/README.md)
- [modules/module_08](../../modules/module_08)
