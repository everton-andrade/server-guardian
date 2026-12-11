# Pastas de hardening

[Voltar ao mapa](README.md#pastas)

Cada linha mostra o caminho, sua finalidade e a empresa responsável pelos arquivos desse ramo.

## Árvore visual

<details><summary>hardening até hardening/testes-frota</summary>

```mermaid
flowchart TD
    D0["hardening"]
    D1["evidencias"]
    D0 --> D1
    D2["debian"]
    D1 --> D2
    D3["ubuntu"]
    D1 --> D3
    D4["testes-frota"]
    D0 --> D4
```

</details>

- [hardening](../../hardening) — Instalar componentes privilegiados e conferir os ciclos publicados. **audit, platform**.

## evidencias

- [hardening/evidencias](../../hardening/evidencias) — Consultar medições de hardening por sistema. **audit**.
- [hardening/evidencias/debian](../../hardening/evidencias/debian) — Conferir aplicação e rollback medidos em debian. **audit**.
- [hardening/evidencias/ubuntu](../../hardening/evidencias/ubuntu) — Conferir aplicação e rollback medidos em ubuntu. **audit**.

## testes-frota

- [hardening/testes-frota](../../hardening/testes-frota) — Conferir ensaios de operações em grupo. **audit**.
