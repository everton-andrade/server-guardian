# ORDEM TÉCNICA AO MÓDULO 00 — SG08-C02 — INTEGRAÇÃO FINAL

**Solicitante:** responsável pelo Módulo 08 — Licenciamento Comercial.

**Objetivo:** integrar a verificação comercial do SG08 antes do início efetivo de **novas** operações licenciadas. Não modificar o broker privilegiado, as assinaturas operacionais ou o esquema de evidências sem justificativa e aprovação específica. A responsabilidade pela implementação no Controller permanece do Módulo 00.

## Interfaces já existentes no SG08

- `modules.module_08.adapters.controller.validate_entitlement(...)` retorna `EntitlementResult`, com `commercially_eligible`, `status` e `operation_permitted=False`.
- `modules.module_08.adapters.sg00_preflight_bridge.evaluate_sg00_sg08_gate(...)` retorna `GateResult` com `execution_permitted=False` sempre.
- `RequestKind`: `NEW_HARDENING`, `CONTINUE_TRANSACTION`, `ROLLBACK`, `RECOVER_TRANSACTION`, `RECOVER_CONNECTIVITY`, `VERIFY_EVIDENCE`, `EXPORT_EXISTING_REPORT`, `RECOVERY_DIAGNOSTIC`.

**NÃO** interpretar `READY_FOR_PLANNING` como autorização de hardening. A autorização operacional do SG00 deve continuar obrigatória e independente.

## Alteração solicitada ao responsável do Módulo 00

1. Identificar e documentar **todos os pontos reais de entrada** capazes de iniciar uma transação de hardening (CLI, orquestrador, gateway e chamadas internas), inclusive os que contornam o preflight informativo.
2. Antes de criar/iniciar uma **nova** transação licenciada, obter a decisão comercial do SG08 a partir de artefatos assinados e estado local confiável; nenhuma propriedade de `server_id`, `installation_id`, lista de servidores ou sinal de transação preexistente pode ser confiada a entrada arbitrária do cliente.
3. Sem licença/ativação/revogação válida ou em erro de leitura/timeout, recusar **apenas a nova operação licenciada** (fail closed), preservando motivo estruturado para auditoria. Não fazer fallback para uma licença gratuita que conceda recursos pagos.
4. A edição Community terá sua própria política de controles permitidos; não usar licença inválida como forma de entrar automaticamente na Community durante uma operação Professional.
5. Manter autorização de segurança existente, anti-replay, autorização do broker, backup e evidências como verificações independentes. `commercially_eligible=True` **nunca** substitui aprovação técnica.
6. Não executar o gate de licença após iniciar a transação nem em `CONTINUE_TRANSACTION`, `ROLLBACK`, `RECOVER_TRANSACTION`, `RECOVER_CONNECTIVITY`, `VERIFY_EVIDENCE`, `EXPORT_EXISTING_REPORT`, `RECOVERY_DIAGNOSTIC`. Essas rotas continuam sujeitas à autenticação e autorização operacional apropriadas, mas **não** a licença comercial.
7. Em falha durante transação, preservar journal, mecanismos transacionais, registro de eventos e recuperação; não alterar/descartar evidências preexistentes.
8. Registrar somente `status`, tipo de operação e códigos de motivo; não registrar dados de identidade desnecessários, chaves privadas nem o documento completo da licença.
9. Propor alterações de interface compartilhada **antes** de implementá-las. Manter compatibilidade Python >=3.10 e ambientes Ubuntu/Debian do contrato.

## Testes de aceitação obrigatórios no ambiente autorizado

- Operação Professional nova com licença/ativação válidas, servidor registrado e lista de revogação atual: gate comercial elegível; execução ainda exige aprovação SG00.
- Licença ausente, adulterada, expirada, revogada, chave emissora desconhecida, ativação vinculada a outro Controller, limite excedido, lista de revogação indisponível: bloquear somente a nova operação paga.
- Community: executar somente os 3–5 controles homologados pelo Módulo 03; qualquer recurso não incluído deve ser recusado.
- Operação iniciada antes do vencimento: prosseguir sem revalidar licença durante a transação.
- Rollback e recuperação com licença ausente/expirada/revogada: preservar funcionamento, inclusive depois de interrupção simulada e reinício.
- Falha do SG08 (exceção, timeout ou arquivo corrompido): registrar recusa da operação nova, sem crash ou bloqueio das funções de recuperação.
- Rotas alternativas não podem iniciar hardening ignorando o gate; teste negativo para bypass.
- Testes do broker e do journal anteriores continuam aprovados; preservação de arquivos e evidências comprovada.

## Evidência e entrega esperada

- Lista dos pontos de entrada auditados e alterações mínimas propostas.
- Testes unitários e de integração, além de demonstração de rollback real na VM isolada (nunca em produção).
- Saídas estruturadas distinguindo recusa comercial, recusa operacional, execução autorizada e recuperação.
- Relatório de regressão completo SG00 + SG08 e checklist de reversão das alterações.

**Restrições:** não alterar arquivos do Módulo 08 sem coordenação; nenhuma operação privilegiada controlada diretamente pelo Módulo 08; a versão atual do gate é consultiva e não autoriza execução.
