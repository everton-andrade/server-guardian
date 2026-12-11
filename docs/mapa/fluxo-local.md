# Testar um ajuste em uma máquina

**LOCAL · Platform.** Debian 13, assistente local.

[Voltar às operações](README.md#operacoes)

```mermaid
flowchart TD
    N010["LOCAL-010 · Conferir o computador"]
    N010 -->|experimentar ajuste| N020
    N020["LOCAL-020 · Vincular a identidade"]
    N020 --> N030
    N030["LOCAL-030 · Revisar o valor atual"]
    N030 -->|autorizado| N040
    N030 -->|já protegido| N070
    N040["LOCAL-040 · Aplicar a alteração"]
    N040 --> N050
    N050["LOCAL-050 · Verificar persistência"]
    N050 -->|operador solicita restaurar| N060
    N050 -->|manter| N070
    N060["LOCAL-060 · Restaurar o valor original"]
    N060 --> N070
    N070["LOCAL-070 · Consultar os recibos"]
```

## Etapas para consulta

Responsável pelo fluxo: **Platform**.

| Etapa | Quem atua | Entrada | Evidência ou saída | Próxima etapa |
|---|---|---|---|---|
| LOCAL-010 · Conferir o computador | Platform | Conta comum e sistema local | Diagnóstico para revisão | experimentar ajuste → 020 |
| LOCAL-020 · Vincular a identidade | Platform | Consentimento para instalar e cadastrar | Identidade do Controller e vínculo do broker | 030 |
| LOCAL-030 · Revisar o valor atual | Platform | Recibo assinado de consulta | Valor original e plano de alteração | autorizado → 040, já protegido → 070 |
| LOCAL-040 · Aplicar a alteração | Platform | Plano aprovado | Recibo da aplicação | 050 |
| LOCAL-050 · Verificar persistência | Platform | Nova abertura após reboot | Consulta à mesma transação | operador solicita restaurar → 060, manter → 070 |
| LOCAL-060 · Restaurar o valor original | Platform | Backup e identidade original | Recibo de rollback e verificação após reboot | 070 |
| LOCAL-070 · Consultar os recibos | Platform | Pasta privada da transação | Resultado para o operador | Fim |

## Implementação e roteiro

- [guardian-iniciar.sh](../../guardian-iniciar.sh)
- [docs/TESTE-UMA-MAQUINA.md](../TESTE-UMA-MAQUINA.md)
