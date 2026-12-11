# Pastas de controls

[Voltar ao mapa](README.md#pastas)

Cada linha mostra o caminho, sua finalidade e a empresa responsável pelos arquivos desse ramo.

## Árvore visual

<details><summary>controls até controls/templates</summary>

```mermaid
flowchart TD
    D0["controls"]
    D1["benchmarks"]
    D0 --> D1
    D2["homologation"]
    D0 --> D2
    D3["templates"]
    D0 --> D3
```

</details>

- [controls](../../controls) — Definir, contribuir e homologar controles versionados. **platform**.

## benchmarks

- [controls/benchmarks](../../controls/benchmarks) — Comparar controles contribuídos. **platform**.

## homologation

- [controls/homologation](../../controls/homologation) — Guardar declarações de homologação por versão. **platform**.

## templates

- [controls/templates](../../controls/templates) — Disponibilizar modelos para contribuição. **platform**.
