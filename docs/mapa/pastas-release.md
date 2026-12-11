# Pastas de release

[Voltar ao mapa](README.md#pastas)

Cada linha mostra o caminho, sua finalidade e a empresa responsável pelos arquivos desse ramo.

## Árvore visual

<details><summary>release até release/acceptance-results/evidence/fleet</summary>

```mermaid
flowchart TD
    D0["release"]
    D1["acceptance-results"]
    D0 --> D1
    D2["evidence"]
    D1 --> D2
    D3["debian-cli"]
    D2 --> D3
    D4["reports"]
    D3 --> D4
    D5["api"]
    D4 --> D5
    D6["debian-desktop"]
    D2 --> D6
    D7["reports"]
    D6 --> D7
    D8["api"]
    D7 --> D8
    D9["audio"]
    D7 --> D9
    D10["gui"]
    D7 --> D10
    D11["screenshots"]
    D7 --> D11
    D12["desktop"]
    D2 --> D12
    D13["reports"]
    D12 --> D13
    D14["api"]
    D13 --> D14
    D15["audio"]
    D13 --> D15
    D16["screenshots"]
    D13 --> D16
    D17["fleet"]
    D2 --> D17
```

</details>

<details><summary>release/acceptance-results/evidence/producer-code até release/downloads</summary>

```mermaid
flowchart TD
    D0["release"]
    D1["acceptance-results"]
    D0 --> D1
    D2["evidence"]
    D1 --> D2
    D18["producer-code"]
    D2 --> D18
    D19["server"]
    D2 --> D19
    D20["reports"]
    D19 --> D20
    D21["api"]
    D20 --> D21
    D22["artifacts"]
    D0 --> D22
    D23["downloads"]
    D0 --> D23
```

</details>

- [release](../../release) — Consultar metadados, artefatos e aceitação das versões. **platform**.

## acceptance-results

- [release/acceptance-results](../../release/acceptance-results) — Consultar a matriz de aceitação da versão. **platform**.
- [release/acceptance-results/evidence](../../release/acceptance-results/evidence) — Resultados de aceitação de versão · evidence. **platform**.
- [release/acceptance-results/evidence/debian-cli](../../release/acceptance-results/evidence/debian-cli) — Resultados de aceitação de versão · debian cli. **platform**.
- [release/acceptance-results/evidence/debian-cli/reports](../../release/acceptance-results/evidence/debian-cli/reports) — Resultados de aceitação de versão · reports. **platform**.
- [release/acceptance-results/evidence/debian-cli/reports/api](../../release/acceptance-results/evidence/debian-cli/reports/api) — Resultados de aceitação de versão · contratos da API. **platform**.
- [release/acceptance-results/evidence/debian-desktop](../../release/acceptance-results/evidence/debian-desktop) — Resultados de aceitação de versão · debian desktop. **platform**.
- [release/acceptance-results/evidence/debian-desktop/reports](../../release/acceptance-results/evidence/debian-desktop/reports) — Resultados de aceitação de versão · reports. **platform**.
- [release/acceptance-results/evidence/debian-desktop/reports/api](../../release/acceptance-results/evidence/debian-desktop/reports/api) — Resultados de aceitação de versão · contratos da API. **platform**.
- [release/acceptance-results/evidence/debian-desktop/reports/audio](../../release/acceptance-results/evidence/debian-desktop/reports/audio) — Resultados de aceitação de versão · áudio virtual. **platform**.
- [release/acceptance-results/evidence/debian-desktop/reports/gui](../../release/acceptance-results/evidence/debian-desktop/reports/gui) — Resultados de aceitação de versão · sessão gráfica. **platform**.
- [release/acceptance-results/evidence/debian-desktop/reports/screenshots](../../release/acceptance-results/evidence/debian-desktop/reports/screenshots) — Resultados de aceitação de versão · capturas da sessão gráfica. **platform**.
- [release/acceptance-results/evidence/desktop](../../release/acceptance-results/evidence/desktop) — Resultados de aceitação de versão · desktop. **platform**.
- [release/acceptance-results/evidence/desktop/reports](../../release/acceptance-results/evidence/desktop/reports) — Resultados de aceitação de versão · reports. **platform**.
- [release/acceptance-results/evidence/desktop/reports/api](../../release/acceptance-results/evidence/desktop/reports/api) — Resultados de aceitação de versão · contratos da API. **platform**.
- [release/acceptance-results/evidence/desktop/reports/audio](../../release/acceptance-results/evidence/desktop/reports/audio) — Resultados de aceitação de versão · áudio virtual. **platform**.
- [release/acceptance-results/evidence/desktop/reports/screenshots](../../release/acceptance-results/evidence/desktop/reports/screenshots) — Resultados de aceitação de versão · capturas da sessão gráfica. **platform**.
- [release/acceptance-results/evidence/fleet](../../release/acceptance-results/evidence/fleet) — Resultados de aceitação de versão · fleet. **platform**.
- [release/acceptance-results/evidence/producer-code](../../release/acceptance-results/evidence/producer-code) — Resultados de aceitação de versão · producer code. **platform**.
- [release/acceptance-results/evidence/server](../../release/acceptance-results/evidence/server) — Resultados de aceitação de versão · server. **platform**.
- [release/acceptance-results/evidence/server/reports](../../release/acceptance-results/evidence/server/reports) — Resultados de aceitação de versão · reports. **platform**.
- [release/acceptance-results/evidence/server/reports/api](../../release/acceptance-results/evidence/server/reports/api) — Resultados de aceitação de versão · contratos da API. **platform**.

## artifacts

- [release/artifacts](../../release/artifacts) — Guardar artefatos de distribuição versionados. **platform**.

## downloads

- [release/downloads](../../release/downloads) — Guardar entregas disponíveis. **platform**.
