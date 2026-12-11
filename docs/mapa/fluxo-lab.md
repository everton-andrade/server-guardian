# Homologar Debian CLI ou XFCE

**LAB · Labs.** VM descartável e fixture com 100 pedidos.

[Voltar às operações](README.md#operacoes)

```mermaid
flowchart TD
    N010["LAB-010 · Preparar a bancada"]
    N010 --> N020
    N020["LAB-020 · Medir a referência"]
    N020 --> N030
    N030["LAB-030 · Aplicar o perfil escolhido"]
    N030 -->|aplicado| N040
    N030 -->|falha| N060
    N040["LAB-040 · Reiniciar a máquina"]
    N040 --> N050
    N050["LAB-050 · Repetir as medições"]
    N050 --> N060
    N060["LAB-060 · Restaurar a bancada"]
    N060 --> N070
    N070["LAB-070 · Conferir a recuperação"]
```

## Etapas para consulta

Responsável pelo fluxo: **Labs**.

| Etapa | Quem atua | Entrada | Evidência ou saída | Próxima etapa |
|---|---|---|---|---|
| LAB-010 · Preparar a bancada | Labs | Papel da VM, console, API e acesso SSH | Imagem identificada e checkpoint de recuperação | 020 |
| LAB-020 · Medir a referência | Labs | VM com aplicação de teste | Lynis, acesso autorizado e hash dos dados | 030 |
| LAB-030 · Aplicar o perfil escolhido | Labs | CLI preparado ou XFCE preparado com pacotes | Journal e configurações do perfil | aplicado → 040, falha → 060 |
| LAB-040 · Reiniciar a máquina | Operador do Labs | Acesso de recuperação disponível | Novo identificador de boot | 050 |
| LAB-050 · Repetir as medições | Labs | Mesmo auditor e mesma fixture | Lynis, API, acesso e sessão gráfica no XFCE | 060 |
| LAB-060 · Restaurar a bancada | Operador do Labs | CLI admite reversão por etapa; checkpoint para recuperação integral | Estado restaurado para revalidar | 070 |
| LAB-070 · Conferir a recuperação | Labs | Acesso, dados e relatórios das fases | Comparação e limites da homologação | Fim |

## Implementação e roteiro

- [companies/labs/sectors/validation/debian13/README.md](../../companies/labs/sectors/validation/debian13/README.md)
- [docs/qualifications/REFERENCIAS-DEBIAN.md](../qualifications/REFERENCIAS-DEBIAN.md)
