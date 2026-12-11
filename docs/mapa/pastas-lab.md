# Pastas de lab

[Voltar ao mapa](README.md#pastas)

Cada linha mostra o caminho, sua finalidade e a empresa responsável pelos arquivos desse ramo.

## Árvore visual

<details><summary>lab até lab/reference_api/tests</summary>

```mermaid
flowchart TD
    D0["lab"]
    D1["fixtures"]
    D0 --> D1
    D2["reference_api"]
    D0 --> D2
    D3["migrations"]
    D2 --> D3
    D4["tests"]
    D2 --> D4
```

</details>

- [lab](../../lab) — Preparar convidados, aplicar perfis experimentais e medir recuperação. **labs**.

## fixtures

- [lab/fixtures](../../lab/fixtures) — Fornecer dados controlados de teste. **labs**.

## reference_api

- [lab/reference_api](../../lab/reference_api) — Exercitar a API da bancada. **labs**.
- [lab/reference_api/migrations](../../lab/reference_api/migrations) — Evoluir o esquema de dados. **labs**.
- [lab/reference_api/tests](../../lab/reference_api/tests) — Verificar comportamento, isolamento, integração e recuperação. **labs**.
