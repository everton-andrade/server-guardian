# SG08 — Bloco 02: avaliação comercial, sem autorização operacional

## Contrato

`evaluate_license_policy(document, trusted_keys, *, operation, server_id, registered_server_ids, now=None)` verifica a assinatura pelo Bloco 01, a janela UTC, a funcionalidade contratada e o limite hipotético de servidores. Não modifica a lista recebida nem registra ou ativa servidores.

O resultado `PENDING_ACTIVATION` significa apenas que as regras comerciais avaliadas foram satisfeitas; **nunca** autoriza hardening ou acesso privilegiado. `operation_permitted` permanece `False` em todos os resultados. Integração com o Controller, identidade e confirmação de ativação são assuntos dos blocos 03, 04 e 06.

| Código | Significado |
|---|---|
| `pending_activation` | Assinatura e política válidas, mas ativação não verificada |
| `not_yet_valid` | Antes de `not_before` |
| `expired` | Em ou após `expires_at` (limite exclusivo) |
| `feature_not_licensed` | Operação fora do conjunto de recursos assinados |
| `server_limit_exceeded` | A união dos IDs existentes com o servidor solicitado excede `max_servers` |
| `invalid_request` | Entrada da avaliação inválida ou relógio não UTC-conversível |
| `invalid_license` | Licença rejeitada pelo verificador criptográfico |

Somente recursos reconhecidos `inventory`, `audit`, `hardening`, `advanced_reports` podem ser consultados. Identificadores de servidores são valores externos, recebidos por integração confiável futura (não inventariados por SG08). Duplicatas são rejeitadas. Relógio é obtido do host caso `now` não seja fornecido; sem autoridade de tempo, o modo offline não impede retrocesso malicioso do relógio.

## Delimitação

- Community sem chave/ativação e seleção dos 3–5 controles seguros ficarão pendentes de contrato e homologação técnica pelo Módulo 03; não liberar hardening Community por esta API.
- O Bloco 02 não persiste ocupação de licenças, não valida instâncias e não executa comandos.
- Os limites de `max_servers` do Bloco 01 são preservados. Expiração não afeta rollback nem evidências.
- A função não detecta concorrência, duplicação entre Controllers ou alterações locais maliciosas no verificador Python.

## Aprovação

`SG08_POLICY=PASS` após executar todos os testes do Módulo 08 na v0.3, sem alterar outros módulos.
