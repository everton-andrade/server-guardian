# Criar um cenário fictício

**DADOS · Labs.** Processamento local.

[Voltar às operações](README.md#operacoes)

```mermaid
flowchart TD
    N010["DADOS-010 · Selecionar setor e fontes"]
    N010 --> N020
    N020["DADOS-020 · Revisar a amostra"]
    N020 -->|aprovada| N030
    N030["DADOS-030 · Gerar os dados"]
    N030 -->|exportação solicitada| N040
    N040["DADOS-040 · Revisar a exportação"]
```

## Etapas para consulta

Responsável pelo fluxo: **Labs**.

| Etapa | Quem atua | Entrada | Evidência ou saída | Próxima etapa |
|---|---|---|---|---|
| DADOS-010 · Selecionar setor e fontes | Labs | Escolhas do cliente e metadados permitidos | Perfil estrutural local | 020 |
| DADOS-020 · Revisar a amostra | Cliente ou operador | Prévia para o operador | Aprovação vinculada ao perfil | aprovada → 030 |
| DADOS-030 · Gerar os dados | Labs | Perfil revisado e gerador escolhido | Conjunto fictício local para o ensaio | exportação solicitada → 040 |
| DADOS-040 · Revisar a exportação | Labs | Seleção reduzida e confirmação própria | Arquivo preparado para entrega | Fim |

## Implementação e roteiro

- [docs/lab/ASSISTENTE-LOCAL.md](../lab/ASSISTENTE-LOCAL.md)
- [docs/lab/DADOS-SINTETICOS.md](../lab/DADOS-SINTETICOS.md)
