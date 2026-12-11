# Pastas de tests

[Voltar ao mapa](README.md#pastas)

Cada linha mostra o caminho, sua finalidade e a empresa responsável pelos arquivos desse ramo.

## Árvore visual

<details><summary>tests até tests/saas/training</summary>

```mermaid
flowchart TD
    D0["tests"]
    D1["audit"]
    D0 --> D1
    D2["commerce"]
    D0 --> D2
    D3["fixtures"]
    D0 --> D3
    D4["usg"]
    D3 --> D4
    D5["labs"]
    D0 --> D5
    D6["pentest"]
    D0 --> D6
    D7["policies"]
    D0 --> D7
    D8["response"]
    D0 --> D8
    D9["saas"]
    D0 --> D9
    D10["training"]
    D9 --> D10
```

</details>

- [tests](../../tests) — Verificar comportamento, isolamento, integração e recuperação. **audit, pentest, platform, response**.

## audit

- [tests/audit](../../tests/audit) — Verificar os contratos de audit. **audit**.

## commerce

- [tests/commerce](../../tests/commerce) — Verificar os contratos de commerce. **audit**.

## fixtures

- [tests/fixtures](../../tests/fixtures) — Dados controlados para testes. **audit**.
- [tests/fixtures/usg](../../tests/fixtures/usg) — Dados controlados para testes. **audit**.

## labs

- [tests/labs](../../tests/labs) — Verificar os contratos de labs. **audit**.

## pentest

- [tests/pentest](../../tests/pentest) — Verificar os contratos de pentest. **pentest**.

## policies

- [tests/policies](../../tests/policies) — Verificar os contratos de policies. **audit**.

## response

- [tests/response](../../tests/response) — Verificar os contratos de response. **response**.

## saas

- [tests/saas](../../tests/saas) — Verificar os contratos de saas. **platform**.
- [tests/saas/training](../../tests/saas/training) — Verificar os contratos de training. **platform**.
