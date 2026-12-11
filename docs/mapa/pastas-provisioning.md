# Pastas de provisioning

[Voltar ao mapa](README.md#pastas)

Cada linha mostra o caminho, sua finalidade e a empresa responsável pelos arquivos desse ramo.

## Árvore visual

<details><summary>provisioning até provisioning/systemd</summary>

```mermaid
flowchart TD
    D0["provisioning"]
    D1["assets"]
    D0 --> D1
    D2["lib"]
    D0 --> D2
    D3["systemd"]
    D0 --> D3
```

</details>

- [provisioning](../../provisioning) — Preparar a instalação e os serviços do sistema. **platform**.

## assets

- [provisioning/assets](../../provisioning/assets) — Fornecer recursos de provisionamento. **platform**.

## lib

- [provisioning/lib](../../provisioning/lib) — Compartilhar rotinas de provisionamento. **platform**.

## systemd

- [provisioning/systemd](../../provisioning/systemd) — Instalar unidades do sistema. **platform**.
