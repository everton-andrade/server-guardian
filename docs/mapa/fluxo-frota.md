# Cadastrar Controller, Agent e grupo

**FROTA · Platform.** Frota administrada.

[Voltar às operações](README.md#operacoes)

```mermaid
flowchart TD
    N010["FROTA-010 · Preparar identidades"]
    N010 --> N020
    N020["FROTA-020 · Cadastrar a máquina"]
    N020 --> N030
    N030["FROTA-030 · Montar o grupo"]
```

## Etapas para consulta

Responsável pelo fluxo: **Platform**.

| Etapa | Quem atua | Entrada | Evidência ou saída | Próxima etapa |
|---|---|---|---|---|
| FROTA-010 · Preparar identidades | Platform | Controller e máquinas acessíveis por SSH | Identidades e chaves de host verificadas | 020 |
| FROTA-020 · Cadastrar a máquina | Platform | Identidade do Agent e acesso aprovado | Registro do alvo | 030 |
| FROTA-030 · Montar o grupo | Platform | Alvos cadastrados e verificações da aplicação | Grupo disponível para planejar a campanha HARD | Fim |

## Implementação e roteiro

- [docs/TESTE-VARIAS-MAQUINAS.md](../TESTE-VARIAS-MAQUINAS.md)
- [docs/PRIMEIRO-CICLO-FROTA.md](../PRIMEIRO-CICLO-FROTA.md)
